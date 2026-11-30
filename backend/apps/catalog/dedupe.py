"""Find products that are the same thing written differently and merge them after a person confirms.

Rules first (same folded words in the same category -> 'same_key'); then near pairs with identical numbers
(sizes, weights, marks must match: 25 kg is not 50 kg) are shown to AI, which only proposes ('ai')."""
import re
from itertools import combinations

from django.db import transaction
from django.db import models
from django.db.models import Count
from django.utils import timezone

from .models import MergeSuggestion, Offer, Product
from .text import dedupe_key, words

MAX_AI_PAIRS = 50
NUM = re.compile(r'\d')


def _numbers(name):
    return {w for w in words(name) if NUM.search(w)}


def _jaccard(a, b):
    a, b = set(words(a)), set(words(b))
    return len(a & b) / len(a | b) if a | b else 0


def _suggest(a, b, reason):
    # target = the card with more offers (then the older one): fewer moves, stable URLs
    src, dst = sorted([a, b], key=lambda p: (-p.n, p.id))[::-1]
    if MergeSuggestion.objects.filter(source__in=[a, b], target__in=[a, b]).exists():
        return None
    return MergeSuggestion.objects.create(source=src, source_name=src.name, target=dst, reason=reason)


def scan(user=None, use_ai=True):
    """Create suggestions. Returns {'same_key': n, 'ai': n}."""
    from apps.ai import service as ai
    made = {'same_key': 0, 'ai': 0}
    products = list(Product.objects.annotate(n=Count('offers')).order_by('category_id', 'id'))
    by_cat = {}
    for p in products:
        by_cat.setdefault(p.category_id, []).append(p)
    near = []
    for group in by_cat.values():
        keys = {}
        for p in group:
            keys.setdefault(dedupe_key(p.name), []).append(p)
        for same in keys.values():
            for a, b in zip(same, same[1:]):
                made['same_key'] += bool(_suggest(a, b, 'same_key'))
        if len(group) > 400:            # pairwise check stays cheap: big categories rely on the exact rule
            continue
        for a, b in combinations(group, 2):
            if dedupe_key(a.name) != dedupe_key(b.name) and _numbers(a.name) == _numbers(b.name) \
                    and _jaccard(a.name, b.name) >= 0.6:
                near.append((a, b))
    if not use_ai:
        return made
    system = ('You check a construction-materials catalog for duplicate cards. Two names are the SAME product only '
              'if a buyer would accept either (same material, grade, size, packaging). Reply "yes" or "no".')
    for a, b in near[:MAX_AI_PAIRS]:
        try:
            answer = ai.complete(system, f'1: {a.name[:200]}\n2: {b.name[:200]}', 'dedupe', user=user)
        except ai.AIUnavailable:
            break
        if answer.strip().lower().startswith('yes'):
            made['ai'] += bool(_suggest(a, b, 'ai'))
    return made


@transaction.atomic
def merge(suggestion_id, staff):
    s = MergeSuggestion.objects.select_for_update().select_related('source', 'target').get(pk=suggestion_id)
    if s.status != MergeSuggestion.Status.NEW:
        raise ValueError('invalid_state')
    src, dst = s.source, s.target
    for o in Offer.objects.select_for_update().filter(product=src):
        mine = Offer.objects.select_for_update().filter(product=dst, seller=o.seller).first()
        if mine is None:
            o.product = dst
            o.save(update_fields=['product'])
            continue
        if o.confirmed_at > mine.confirmed_at:        # the seller's fresher price wins
            mine.price, mine.stock, mine.cost_price, mine.active, mine.confirmed_at = \
                o.price, o.stock, o.cost_price, o.active, o.confirmed_at
            mine.save()
        o.delete()
    changed = []
    for f in ('brand', 'grade', 'description', 'image', 'unit'):
        if not getattr(dst, f) and getattr(src, f):
            setattr(dst, f, getattr(src, f))
            changed.append(f)
    if dst.weight_kg is None and src.weight_kg is not None:
        dst.weight_kg = src.weight_kg
        changed.append('weight_kg')
    if changed:
        dst.save(update_fields=changed)
    now = timezone.now()
    s.status, s.decided_by, s.decided_at = MergeSuggestion.Status.MERGED, staff, now
    s.save(update_fields=['status', 'decided_by', 'decided_at'])
    # other open suggestions about the removed card are moot; the next scan proposes them against the merged one
    MergeSuggestion.objects.filter(status='new').filter(models.Q(source=src) | models.Q(target=src)).delete()
    src_id = src.id
    src.delete()
    return dst, src_id


def reject(suggestion_id, staff):
    n = MergeSuggestion.objects.filter(pk=suggestion_id, status='new').update(
        status=MergeSuggestion.Status.REJECTED, decided_by=staff, decided_at=timezone.now())
    if not n:
        raise ValueError('invalid_state')
