"""Approximate labour cost for an estimate: quantity of each work type from the calculation x the median price of
verified active masters in the city. Only when feature_masters is on; always marked approximate."""
from decimal import ROUND_HALF_UP, Decimal
from statistics import median

from .models import WORK_UNIT, MasterPrice

# calculator norm key -> (work type, take the basis area or the material need)
NORM_WORK = {
    'wall_block': ('masonry', 'basis'), 'partition_brick': ('masonry', 'basis'),
    'wall_plaster': ('plaster', 'basis'), 'wall_paint': ('paint', 'basis'), 'ceiling_paint': ('paint', 'basis'),
    'facade_paint': ('paint', 'basis'), 'wall_tile': ('tile', 'basis'), 'floor_tile': ('tile', 'basis'),
    'floor_screed': ('screed', 'basis'), 'ceiling_drywall': ('drywall', 'basis'), 'roof_cover': ('roofing', 'basis'),
    'windows': ('windows', 'basis'), 'doors_interior': ('doors', 'need'), 'doors_entrance': ('doors', 'need'),
    'strip_concrete': ('concrete', 'need'), 'slab_concrete': ('concrete', 'need'), 'raft_concrete': ('concrete', 'need'),
    'frame_concrete': ('concrete', 'need'), 'basement_wall_concrete': ('concrete', 'need'),
    'basement_slab_concrete': ('concrete', 'need'),
}


def prices(city):
    rows = MasterPrice.objects.filter(master__active=True, master__verified=True, master__city__iexact=city.strip())
    out = {}
    for work, price in rows.values_list('work', 'price'):
        out.setdefault(work, []).append(price)
    return out


def estimate(lines, city):
    qty = {}
    for ln in lines:
        m = NORM_WORK.get(ln.get('key'))
        if not m:
            continue
        work, src = m
        v = Decimal(str(ln['basis_area'] if src == 'basis' else ln['need']))   # different surfaces add up
        qty[work] = qty.get(work, Decimal('0')) + v
    table = prices(city)
    out, total = [], Decimal('0')
    for work, q in qty.items():
        ps = table.get(work)
        price = Decimal(str(median(ps))).quantize(Decimal('1'), ROUND_HALF_UP) if ps else None
        s = (price * q).quantize(Decimal('1'), ROUND_HALF_UP) if price is not None else None
        total += s or 0
        out.append({'work': work, 'qty': str(q.quantize(Decimal('0.01'))), 'unit': WORK_UNIT.get(work, 'm2'),
                    'price': str(price) if price is not None else None, 'sum': str(s) if s is not None else None,
                    'masters': len(ps or [])})
    return {'lines': out, 'total': str(total), 'approximate': True}
