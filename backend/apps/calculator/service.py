import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from django.db.models import Q

from apps.ai import service as ai
from apps.catalog.models import Category, Offer
from apps.core.lang import by_lang
from apps.core.models import Setting

from .geometry import BASIS_UNIT, ROOF_TYPES, geometry, zone_basis  # noqa: F401  (ROOF_TYPES re-exported for views)
from .models import ConsumptionNorm
from .norms import ROOF_WASTE, standard, to_offer_units

ZONES = ('walls', 'floor', 'ceiling', 'roof', 'structure')


class NormsUnavailable(Exception):
    pass


def zone_area(obj, zone):
    """Area (m2) a "per 1 m2 of this zone" DB norm applies to. Built-in norms use their own basis (norms.py)."""
    return geometry(obj)[zone_basis(obj.type, zone)]


def ensure_norms(obj_type, zone, user=None):
    qs = ConsumptionNorm.objects.filter(object_type=obj_type, zone=zone).select_related('category')
    if qs.exists():
        return list(qs)
    cats = {c.slug: c for c in Category.objects.all()}
    prompt = (f'Object type: {obj_type}. Zone: {zone}. Using building norms and sources found online for Uzbekistan '
              f'(SNiP/ShNQ, supplier data), give APPROXIMATE material consumption per 1 m2 of this zone, including '
              f'typical waste. Use ONLY these category slugs: {", ".join(cats)}. '
              f'Reply with JSON only: [{{"category_slug": str, "per_m2": number, "unit": str, "note": str}}]')
    system = 'You are a construction estimator. Output only JSON. Figures are approximate and must be verified by a specialist.'
    try:
        data = ai.extract_json(ai.complete(system, prompt, 'norms', user=user, web=True))
    except (ai.AIUnavailable, ValueError):
        raise NormsUnavailable()
    out = []
    for item in data if isinstance(data, list) else []:
        cat = cats.get(str(item.get('category_slug', '')))
        try:
            per = Decimal(str(item.get('per_m2')))
        except (InvalidOperation, TypeError):
            continue
        if cat is None or per <= 0 or per > 1000:
            continue
        n, _ = ConsumptionNorm.objects.get_or_create(
            object_type=obj_type, zone=zone, category=cat,
            defaults={'per_m2': per, 'unit': str(item.get('unit', ''))[:20], 'note': str(item.get('note', ''))[:300],
                      'source': 'ai'})
        out.append(n)
    if not out:
        raise NormsUnavailable()
    return out




@dataclass
class Spec:
    """One material line to compute: built-in norm or DB norm, normalised."""
    key: str
    category: Category
    basis: str
    per_m2: float
    unit: str
    notes: dict
    source: str
    reviewed: bool


def _db_spec(n, obj_type, zone):
    note = n.note or ''
    return Spec(f'db_{n.category.slug}', n.category, zone_basis(obj_type, zone), float(n.per_m2), n.unit,
                {'uz': note, 'ru': note, 'en': note}, n.source, n.reviewed)


def norms_for(obj_type, zone, user=None, cats=None):
    """Lines for one zone of one object type, in priority order:
    1. DB norms staff wrote or reviewed (they replace the built-in norm of the same category in this zone);
    2. built-in engineering norms (norms.py) for categories the catalog has;
    3. only when neither covers the zone: older DB norms or, failing that, AI-researched norms (cached, unreviewed)."""
    if obj_type == 'apartment' and zone in ('roof', 'structure'):
        return []
    cats = cats if cats is not None else {c.slug: c for c in Category.objects.all()}
    db = list(ConsumptionNorm.objects.filter(object_type=obj_type, zone=zone).select_related('category'))
    trusted = [n for n in db if n.reviewed or n.source == 'staff']
    taken = {n.category.slug for n in trusted}
    out = [_db_spec(n, obj_type, zone) for n in trusted]
    for s in standard(obj_type, zone):
        if s.category in cats and s.category not in taken:
            out.append(Spec(s.key, cats[s.category], s.basis, s.per_m2, s.unit, s.note, 'standard', True))
    if out:
        return out
    if zone == 'structure' and not db:
        return []        # no concrete/rebar categories in the catalog: nothing to buy, no AI guess
    return [_db_spec(n, obj_type, zone) for n in (db or ensure_norms(obj_type, zone, user))]


def candidate_offers(category, city):
    cat_ids = [category.id] + list(category.children.values_list('id', flat=True))
    from apps.catalog.models import live_offers
    qs = (live_offers().filter(product__category_id__in=cat_ids)
          .select_related('product', 'seller').prefetch_related('seller__delivery_rules').order_by('price'))
    city_l = city.strip().lower()
    out = []
    for o in qs[:200]:
        rule = next((r for r in o.seller.delivery_rules.all() if r.region.strip().lower() == city_l), None)
        if rule is not None:
            out.append((o, rule.cost))
    return out


def _num(x):
    """Decimal-safe string: whole numbers without decimals, others with up to 2."""
    d = Decimal(str(round(x, 2)))
    return str(d.quantize(Decimal('1')) if d == d.to_integral() else d.normalize())


def offer_option(o, dcost, need, spec):
    qty, assumed = to_offer_units(need, spec.unit, o.product.unit, o.product.name, spec.category.slug)
    mismatch = qty is None
    if mismatch:   # the seller's unit cannot be converted: shown with a warning, never preferred over a convertible one
        qty = math.ceil(need - 1e-9)
    if o.stock < Decimal(str(qty)):
        return None
    return {'offer_id': o.id, 'product': o.product.name, 'seller_id': o.seller_id, 'seller': o.seller.company_name,
            'unit_price': str(o.price), 'unit': o.product.unit, 'qty': _num(qty),
            'line_total': str((o.price * Decimal(str(qty))).quantize(Decimal('0.01'))), 'delivery': str(dcost),
            'unit_mismatch': mismatch, 'assumed_pack': assumed}


def calculate(obj, zones, user=None):
    geo = geometry(obj)
    cats = {c.slug: c for c in Category.objects.all()}
    lines, sellers_delivery = [], {}
    for zone in zones:
        for spec in norms_for(obj.type, zone, user, cats):
            area = geo[spec.basis]
            if area <= 0:
                continue
            per = spec.per_m2
            if spec.source == 'standard' and spec.basis == 'roof':
                per *= ROOF_WASTE.get(geo['info']['roof_type'], 1.1)
            need = area * per
            options = [x for x in (offer_option(o, d, need, spec) for o, d in candidate_offers(spec.category, obj.city)) if x]
            options.sort(key=lambda x: (x['unit_mismatch'], Decimal(x['line_total'])))
            best = options[0] if options else None
            lines.append({'zone': zone, 'key': spec.key, 'category': spec.category.slug, 'category_names': {
                              'uz': spec.category.name_uz, 'oz': spec.category.name('oz'), 'ru': spec.category.name_ru,
                              'en': spec.category.name_en},
                          'basis': spec.basis, 'basis_area': _num(area), 'basis_unit': BASIS_UNIT.get(spec.basis, 'm2'), 'per_m2': f'{round(per, 4):g}',
                          'need': _num(need), 'need_unit': spec.unit,
                          'qty': best['qty'] if best else _num(math.ceil(need - 1e-9)), 'unit': best['unit'] if best else spec.unit,
                          'note': spec.notes.get('ru', ''), 'notes': {**spec.notes, 'oz': by_lang(spec.notes, 'oz')},
                          'norm_source': spec.source,
                          'norm_reviewed': spec.reviewed, 'best': best, 'alternatives': options[1:4]})
    total = Decimal('0')
    for ln in lines:
        b = ln['best']
        if b:
            total += Decimal(b['line_total'])
            sellers_delivery[b['seller_id']] = Decimal(b['delivery'])
    delivery = sum(sellers_delivery.values(), Decimal('0'))
    bases = {k: v for k, v in geo.items() if k not in ('info', 'rooms', 'apartment_types', 'warnings')}
    labour = None
    if Setting.get('feature_masters'):        # approximate labour from masters' own prices (median in the city)
        from apps.masters.labour import estimate
        labour = estimate(lines, obj.city)
    return {'lines': lines, 'goods_total': str(total), 'delivery_total': str(delivery), 'labour': labour,
            'total': str(total + delivery), 'approximate': True,
            'geometry': {**geo['info'], 'bases': bases, 'room_list': geo['rooms'], 'apartment_types': geo.get('apartment_types', []),
                         'warnings': geo['warnings']},
            'large_object': float(obj.area) >= float(Setting.get('large_object_area')) or obj.type == 'complex',
            'disclaimer': ai.DISCLAIMER}
