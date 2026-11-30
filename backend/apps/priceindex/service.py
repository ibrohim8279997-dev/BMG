"""Collecting and reading the price index.

Method (shown on the public methodology page): every day, for each basket item and each city, take every approved
seller's live offers for matching products that deliver to that city; one vote per seller (its lowest price); drop
outliers outside 1.5 x IQR when there are 4+ sellers; store median, quartiles, min and max."""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Product, live_offers
from apps.core.models import Setting

from .models import IndexItem, PriceSnapshot, SnapshotRun

CENT = Decimal('0.01')


def on():
    return bool(Setting.get('feature_price_index'))


def min_sellers():
    return max(1, int(Setting.get('index_min_sellers') or 3))


def _q(v):
    return Decimal(v).quantize(CENT, ROUND_HALF_UP)


def quantile(sorted_vals, p):
    """Linear interpolation between closest ranks (the same as Excel's QUARTILE.INC)."""
    if not sorted_vals:
        raise ValueError('empty')
    k = (len(sorted_vals) - 1) * Decimal(str(p))
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def trim(values):
    """Values without outliers (1.5 x IQR) once there are 4+ of them; fewer are kept as they are."""
    v = sorted(values)
    if len(v) < 4:
        return v
    q1, q3 = quantile(v, '0.25'), quantile(v, '0.75')
    iqr = q3 - q1
    lo, hi = q1 - iqr * Decimal('1.5'), q3 + iqr * Decimal('1.5')
    kept = [x for x in v if lo <= x <= hi]
    return kept or v


def products_for(item):
    qs = Product.objects.filter(category__slug=item.category_slug)
    if item.grade:
        qs = qs.filter(grade__iexact=item.grade)
    if item.unit:
        qs = qs.filter(unit__iexact=item.unit)
    if item.keyword:
        qs = qs.filter(Q(name__icontains=item.keyword) | Q(search_key__icontains=item.keyword.lower()))
    return qs


def city_prices(item):
    """{city: ({seller_id: lowest price}, offers seen)} for one item, from live offers only."""
    offers = live_offers().filter(product__in=products_for(item)).select_related('seller') \
        .prefetch_related('seller__delivery_rules')
    out, names = {}, {}
    for o in offers:
        for rule in o.seller.delivery_rules.all():
            city = rule.region.strip()
            if not city:
                continue
            key = city.lower()
            names.setdefault(key, city)
            per_seller, seen = out.get(key, ({}, 0))
            prev = per_seller.get(o.seller_id)
            per_seller[o.seller_id] = o.price if prev is None else min(prev, o.price)
            out[key] = (per_seller, seen + 1)
    return {names[k]: v for k, v in out.items()}


@transaction.atomic
def snapshot(day=None):
    """Price every active item in every city for `day` (today by default). Replaces that day's rows; idempotent."""
    day = day or timezone.localdate()
    PriceSnapshot.objects.filter(date=day).delete()
    rows = 0
    for item in IndexItem.objects.filter(active=True):
        for city, (per_seller, seen) in city_prices(item).items():
            raw = sorted(per_seller.values())
            kept = trim(raw)
            PriceSnapshot.objects.create(
                item=item, city=city, date=day, median=_q(quantile(kept, '0.5')), p25=_q(quantile(kept, '0.25')),
                p75=_q(quantile(kept, '0.75')), low=_q(kept[0]), high=_q(kept[-1]), sellers=len(kept), offers=seen,
                dropped=len(raw) - len(kept))
            rows += 1
    SnapshotRun.objects.update_or_create(date=day, defaults={'rows': rows})
    return rows


def snapshot_if_due(now=None):
    """Called by the 5-minute timer: collect once a day. Runs whether or not the public pages are on (decision 4A:
    the history has to exist before the index is published)."""
    day = timezone.localdate(now or timezone.now())
    if SnapshotRun.objects.filter(date=day).exists():
        return None
    return snapshot(day)


# ---- reading (public pages and the seller cabinet)

def published(qs):
    return qs.filter(sellers__gte=min_sellers())


def latest(item, city, on_or_before=None):
    qs = published(PriceSnapshot.objects.filter(item=item, city__iexact=city))
    if on_or_before is not None:
        qs = qs.filter(date__lte=on_or_before)
    return qs.order_by('-date').first()


def change(item, city, now_snap, days):
    """Percent change of the median against the snapshot `days` earlier (or the closest before it)."""
    if now_snap is None:
        return None
    before = latest(item, city, now_snap.date - timedelta(days=days))
    if before is None or before.median <= 0:
        return None
    return str(((now_snap.median - before.median) * 100 / before.median).quantize(Decimal('0.1'), ROUND_HALF_UP))


def snap_payload(s):
    return {'date': s.date.isoformat(), 'median': str(s.median), 'p25': str(s.p25), 'p75': str(s.p75),
            'low': str(s.low), 'high': str(s.high), 'sellers': s.sellers}


def cities():
    """Cities where at least one item is published, Tashkent first, then by how many items they have."""
    from django.db.models import Count
    rows = published(PriceSnapshot.objects.filter(date__gte=timezone.localdate() - timedelta(days=14))) \
        .values('city').annotate(n=Count('item', distinct=True)).order_by('-n', 'city')
    names = []
    for r in rows:
        if r['city'].lower() not in [n.lower() for n in names]:
            names.append(r['city'])
    names.sort(key=lambda c: (c.lower() != 'tashkent', 0))
    return names


def weekly_series(item, city, weeks=12):
    """One point per week (the last published snapshot on or before each Sunday), oldest first."""
    today = timezone.localdate()
    end = today + timedelta(days=(6 - today.weekday()))
    out, seen = [], set()
    for w in range(weeks - 1, -1, -1):
        s = latest(item, city, end - timedelta(weeks=w))
        if s is not None and s.date not in seen and s.date >= end - timedelta(weeks=w) - timedelta(days=13):
            seen.add(s.date)
            out.append(snap_payload(s))
    return out


def item_summary(item, city, lang):
    s = latest(item, city)
    return {'slug': item.slug, 'name': item.name(lang), 'unit': item.unit, 'category': item.category_slug,
            'city': city, 'now': snap_payload(s) if s else None,
            'change_7d': change(item, city, s, 7), 'change_30d': change(item, city, s, 30)}


def position(seller, lang='ru'):
    """For the seller cabinet: how each of the seller's indexed prices compares with the city median (no other
    seller's price is shown, only the published median)."""
    out = []
    regions = [r.region.strip() for r in seller.delivery_rules.all() if r.region.strip()]
    for item in IndexItem.objects.filter(active=True):
        mine = live_offers().filter(seller=seller, product__in=products_for(item)).order_by('price').first()
        if mine is None:
            continue
        for city in regions:
            s = latest(item, city)
            if s is None or s.median <= 0:
                continue
            diff = ((mine.price - s.median) * 100 / s.median).quantize(Decimal('0.1'), ROUND_HALF_UP)
            out.append({'item': item.name(lang), 'slug': item.slug, 'city': city, 'my_price': str(mine.price),
                        'median': str(s.median), 'diff_percent': str(diff), 'sellers': s.sellers,
                        'date': s.date.isoformat()})
    return out
