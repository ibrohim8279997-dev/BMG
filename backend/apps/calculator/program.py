"""Room program of an object: what rooms there are, what each one is and its size.

House / apartment: {"rooms": [{"type": "kitchen", "floor": 1, "length": 4.2, "width": 3.5}, ...],
                    "basement": {"height": 2.5} | absent}      (house only; basement rooms have floor 0)
Residential complex (JK): {"sections": 2, "floors": 9, "common_pct": 15, "section_width": 16,
                           "apartments": [{"rooms": 2, "area": 62, "per_floor": 2}, ...],   (per_floor = per section)
                           "basement": {"height": 3.0} | absent}

When the client gives no program, a typical one is generated from the room count and area, so every estimate is
computed room by room. The same defaults exist in the browser (frontend/src/lib/house/program.ts).
"""
import math

ROOM_TYPES = ('living', 'bedroom', 'kids', 'office', 'kitchen', 'bathroom', 'toilet', 'hall', 'dressing', 'utility',
              'storage', 'garage')
BASEMENT_H = {'house': (2.0, 3.5, 2.5), 'complex': (2.4, 4.5, 3.0)}   # min, max, default height, m
LIVING = ('living', 'bedroom', 'kids', 'office')          # counted as "rooms"
WINDOWED = LIVING + ('kitchen',)                           # natural light required (window = floor / 8)
WET = ('bathroom', 'toilet')                               # walls tiled to the ceiling
ASPECT = 1.3


def _num(v, lo, hi, cast=float):
    try:
        x = cast(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and lo <= x <= hi else None   # x == x: not NaN


def _rect(area):
    w = math.sqrt(area / ASPECT)
    return round(w * ASPECT, 2), round(w, 2)


def room(kind, area, floor=1):
    length, width = _rect(max(1.0, area))
    return {'type': kind, 'floor': floor, 'length': length, 'width': width}


# ---------------------------------------------------------------- validation (system boundary)
def parse_basement(data, kind):
    """{"height": h} or None (no basement) or False (invalid)."""
    if data in (None, False, '', {}):
        return None
    lo, hi, default = BASEMENT_H[kind]
    h = _num((data.get('height') if isinstance(data, dict) else None) or default, lo, hi)
    return False if h is None else {'height': round(h, 2)}


def parse_rooms(data, floors, kind='house'):
    """{'rooms': [...], 'basement'?: {...}} or None (absent) or False (invalid). An empty room list = typical layout."""
    if data in (None, '', {}):
        return None
    if not isinstance(data, dict):
        return False
    basement = parse_basement(data.get('basement'), 'house') if kind == 'house' else None
    rooms = data.get('rooms') or []
    if basement is False or not isinstance(rooms, list) or len(rooms) > 80 or (not rooms and not basement):
        return False
    lowest = 0 if basement else 1
    out = []
    for r in rooms:
        if not isinstance(r, dict) or r.get('type') not in ROOM_TYPES:
            return False
        length, width = _num(r.get('length'), 0.8, 30), _num(r.get('width'), 0.8, 30)
        fl = _num(r.get('floor', 1), lowest, floors, int)
        if length is None or width is None or fl is None:
            return False
        out.append({'type': r['type'], 'floor': fl, 'length': round(length, 2), 'width': round(width, 2)})
    return {'rooms': out, **({'basement': basement} if basement else {})}


def parse_complex(data):
    if data in (None, '', {}):
        return None
    if not isinstance(data, dict):
        return False
    sections, floors = _num(data.get('sections', 1), 1, 30, int), _num(data.get('floors'), 2, 50, int)
    common = _num(data.get('common_pct', 15), 5, 35)
    depth = _num(data.get('section_width', 16), 10, 30)
    apts = data.get('apartments')
    basement = parse_basement(data.get('basement'), 'complex')
    if None in (sections, floors, common, depth) or basement is False or not isinstance(apts, list) or not 1 <= len(apts) <= 10:
        return False
    mix = []
    for a in apts:
        if not isinstance(a, dict):
            return False
        n, area, per = _num(a.get('rooms'), 0, 6, int), _num(a.get('area'), 18, 400), _num(a.get('per_floor'), 0, 30, int)
        if None in (n, area, per):
            return False
        if per:
            mix.append({'rooms': n, 'area': round(area, 2), 'per_floor': per})
    if not mix:
        return False
    return {'sections': sections, 'floors': floors, 'common_pct': round(common, 1), 'section_width': round(depth, 1),
            'apartments': mix, **({'basement': basement} if basement else {})}


# ---------------------------------------------------------------- typical layouts
def apartment_rooms(n, area, floor=1):
    """A typical n-room flat of `area` m2 (0 = studio): kitchen, bathroom, toilet, hall and the living rooms."""
    fixed = [('kitchen', min(max(6.0, 0.13 * area), 16.0)), ('bathroom', 3.6 if n < 3 else 5.0), ('hall', max(3.5, 0.11 * area))]
    if n >= 2:
        fixed.append(('toilet', 1.6))
    rest = max(8.0, area - sum(a for _, a in fixed))
    kinds = ['living'] + ['bedroom'] * max(0, n - 1) if n else ['living']
    weights = [1.4] + [1.0] * (len(kinds) - 1)
    out = [room(k, a, floor) for k, a in fixed]
    out += [room(k, rest * w / sum(weights), floor) for k, w in zip(kinds, weights)]
    return out


def default_rooms(obj_type, rooms_n, net_area, floors):
    """Typical program when the client listed no rooms. House: day zone downstairs, bedrooms upstairs, bathroom per floor."""
    if obj_type == 'apartment' or floors == 1:
        out = apartment_rooms(rooms_n, net_area)
        if obj_type == 'house' and net_area > 90:
            out.append(room('utility', 4.0))
        return out
    per = net_area / floors
    beds = max(0, rooms_n - 1)
    up = [[] for _ in range(floors - 1)]
    for i in range(beds):
        up[i % (floors - 1)].append('bedroom')
    out = [room('kitchen', max(9.0, 0.16 * per)), room('hall', max(5.0, 0.12 * per)), room('toilet', 2.0), room('utility', 4.0)]
    rest = per - sum(r['length'] * r['width'] for r in out)
    out.append(room('living', max(14.0, rest)))
    for f, kinds in enumerate(up, start=2):
        fixed = [room('hall', max(5.0, 0.12 * per), f), room('bathroom', 5.0, f)]
        rest = per - sum(r['length'] * r['width'] for r in fixed)
        out += fixed + [room(k, max(9.0, rest / max(1, len(kinds))), f) for k in (kinds or ['office'])]
    return out


def basement_rooms(area):
    """Typical basement: boiler/utility room, a hall by the stairs and storage."""
    return [room('hall', max(4.0, 0.12 * area), 0), room('utility', max(6.0, 0.2 * area), 0),
            room('storage', max(6.0, area * 0.68 - 10), 0)]


def area_of(r):
    return r['length'] * r['width']


def summary(rooms):
    return {'rooms': sum(1 for r in rooms if r['type'] in LIVING), 'spaces': len(rooms),
            'area': round(sum(area_of(r) for r in rooms), 2)}


def complex_totals(p):
    """Areas of a JK from its apartment mix. Per floor of one section: flats + common share (corridor, stairs, lifts)."""
    flats = sum(a['area'] * a['per_floor'] for a in p['apartments'])
    floor_area = flats / (1 - p['common_pct'] / 100)
    width = min(p['section_width'], math.sqrt(floor_area))
    length = floor_area / width
    count = sum(a['per_floor'] for a in p['apartments']) * p['floors'] * p['sections']
    rooms = sum(a['rooms'] * a['per_floor'] for a in p['apartments']) * p['floors'] * p['sections']
    return {'flats_per_floor_area': round(flats, 2), 'floor_area': round(floor_area, 2), 'common_area': round(floor_area - flats, 2),
            'section_length': round(length, 2), 'section_width': round(width, 2), 'apartments': count, 'rooms': rooms,
            'gross_area': round(floor_area * p['floors'] * p['sections'], 2)}
