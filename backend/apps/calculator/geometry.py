"""Quantities (bases) every norm is applied to, computed room by room. Pure arithmetic: no DB, no AI.

Bases (m2 unless noted):
  envelope    external walls, net of windows and entrance doors, gable/mono end walls included   (house, JK)
  partitions  internal partitions, one face, net of interior doors                                (house, JK)
  finish      every wall face inside the rooms, net of windows and doors: what gets plastered
  paint       finish minus tiled walls;  wall_tile: bathroom/toilet walls to the ceiling + kitchen apron 0.6 m
  floor       sum of room floor areas (+ common areas of a JK);  ceiling: the same
  roof        real slope area with 0.5 m eaves (0 for an apartment)
  strip_m     house strip foundation, running metres (external walls + half of the ground-floor partitions)
  slab        floor slabs (house: plan x floors; JK: floor area x floors x sections)
  frame       JK columns, walls, stairs: per m2 of gross floor area;  raft: JK foundation slab, m2
  basement_wall   basement external walls (monolithic, below ground), m2;  basement_floor: basement slab, m2
  window      glazing area, m2 (1/8 of the floor of living rooms and kitchens; new builds only)
  doors_int   interior doors, pieces;  doors_ext: entrance doors, pieces (new builds only)
  attic       attic floor to insulate under a pitched house roof, m2
  waterproof      basement walls + floor to be waterproofed, m2
A house basement is floor 0 of the room program: its rooms are finished like any other (no windows: below ground),
and the strip foundation is replaced by the basement slab and walls.
"""
import math

from . import program as pg

HEIGHT = {'apartment': 2.7, 'house': 2.8, 'complex': 3.0}
DOOR_INT = 0.8 * 2.0
DOOR_EXT = 0.9 * 2.1
WINDOW_RATIO = 1 / 8           # glazing : floor area (natural light rule, ShNQ 2.08.01)
APRON = 0.6                    # kitchen splashback height, m
EAVES = 0.5
PARAPET = 0.3
ASPECT = 1.35
ROOMS_SHARE = 0.85             # rooms take ~85% of a house plan (walls, stairs, shafts take the rest)
CORRIDOR = 2.0                 # JK common corridor width, m
ROOF_TYPES = ('gable', 'hip', 'mono', 'flat')
BASIS_UNIT = {'strip_m': 'm', 'doors_int': 'pcs', 'doors_ext': 'pcs'}


def has_geometry(obj):
    return bool(getattr(obj, 'length', None) and getattr(obj, 'width', None))


def room_walls(r, h, entrance=False):
    """Wall faces of one room: gross, windows, doors, net, tiled. Basement rooms (floor 0) have no windows."""
    l, w = r['length'], r['width']
    area = l * w
    win = area * WINDOW_RATIO if r['type'] in pg.WINDOWED and r['floor'] > 0 else 0.0
    door = DOOR_EXT if entrance else DOOR_INT
    net = max(0.0, 2 * (l + w) * h - win - door)
    tile = net if r['type'] in pg.WET else (APRON * max(l, w) if r['type'] == 'kitchen' else 0.0)
    return {'area': area, 'perimeter': 2 * (l + w), 'window': win, 'net': net, 'tile': min(tile, net)}


def _rooms_totals(rooms, h, entrance_in_hall=True, hb=None):
    tot = {'floor': 0.0, 'finish': 0.0, 'tile': 0.0, 'window': 0.0, 'doors': 0}
    hall_done = False
    per_room = []
    for r in rooms:
        ent = entrance_in_hall and r['type'] == 'hall' and not hall_done and r['floor'] == 1
        hall_done = hall_done or ent
        x = room_walls(r, hb if r['floor'] == 0 and hb else h, ent)
        tot['floor'] += x['area']; tot['finish'] += x['net']; tot['tile'] += x['tile']; tot['window'] += x['window']
        tot['doors'] += 0 if r['type'] == 'hall' else 1
        per_room.append({**r, 'area': round(x['area'], 2), 'walls': round(x['net'], 2), 'tile': round(x['tile'], 2)})
    tot['finish'] = max(0.0, tot['finish'] - tot['doors'] * DOOR_INT)   # the other face of each door is in the hall
    return tot, per_room


def _roof(L, W, roof, pitch):
    if roof == 'flat':
        return L * W + 2 * (L + W) * PARAPET
    return (L + 2 * EAVES) * (W + 2 * EAVES) / math.cos(math.radians(pitch))


def geometry(obj):
    t = obj.type if obj.type in HEIGHT else 'house'
    prog = getattr(obj, 'program', None) or {}
    if t == 'complex' and prog.get('apartments'):
        return complex_geometry(obj, prog)
    floors = 1 if t == 'apartment' else max(1, int(obj.floors or 1))
    if has_geometry(obj):
        L, W = float(obj.length), float(obj.width)
        h = float(getattr(obj, 'floor_height', None) or HEIGHT[t])
        roof = (getattr(obj, 'roof_type', '') or 'gable') if t != 'apartment' else 'flat'
        pitch = min(70, max(5, int(getattr(obj, 'roof_pitch', None) or 30)))
    else:
        foot = float(obj.area) / floors
        W = math.sqrt(foot / ASPECT); L = W * ASPECT
        h = HEIGHT[t]
        roof, pitch = ('flat', 0) if t != 'house' else ('gable', 30)
    if roof == 'flat':
        pitch = 0
    foot, perimeter = L * W, 2 * (L + W)
    basement = prog.get('basement') if t == 'house' else None
    hb = basement['height'] if basement else 0.0
    rooms = prog.get('rooms')
    generated = not rooms
    if generated:
        net = foot * floors * (1.0 if t == 'apartment' else ROOMS_SHARE)
        rooms = pg.default_rooms(t, int(getattr(obj, 'rooms', 0) or 0), net, floors)
        if basement:
            rooms = rooms + pg.basement_rooms(foot * ROOMS_SHARE)
    tot, per_room = _rooms_totals(rooms, h, hb=hb)
    out = {'floor': tot['floor'], 'ceiling': tot['floor'], 'finish': tot['finish'], 'wall_tile': tot['tile'],
           'paint': max(0.0, tot['finish'] - tot['tile']), 'envelope': 0.0, 'partitions': 0.0, 'roof': 0.0,
           'strip_m': 0.0, 'slab': 0.0, 'frame': 0.0, 'raft': 0.0, 'basement_wall': 0.0, 'basement_floor': 0.0, 'waterproof': 0.0,
           'window': 0.0, 'doors_int': float(tot['doors']), 'doors_ext': 0.0, 'attic': 0.0}
    warnings = []
    if t != 'apartment':
        tp = math.tan(math.radians(pitch))
        ends = {'gable': W * W * tp / 2, 'mono': W * W * tp + L * W * tp}.get(roof, 0.0)   # ridge along the length
        out['envelope'] = max(0.0, perimeter * h * floors + ends - tot['window'] - DOOR_EXT)
        part_len_1 = 0.0
        for f in range(0 if basement else 1, floors + 1):
            on = [r for r in rooms if r['floor'] == f]
            fh = hb if f == 0 else h
            used = sum(pg.area_of(r) for r in on)
            if used > foot * 0.95:
                warnings.append({'code': 'rooms_exceed_plan', 'floor': f, 'rooms_area': round(used, 2), 'plan_area': round(foot, 2)})
            length = max(0.0, (sum(2 * (r['length'] + r['width']) for r in on) - perimeter) / 2)
            doors = sum(1 for r in on if r['type'] != 'hall')
            out['partitions'] += max(0.0, length * fh - doors * DOOR_INT)
            if f == 1:
                part_len_1 = length
        out['roof'] = _roof(L, W, roof, pitch)
        out['window'], out['doors_ext'] = tot['window'], 1.0
        out['attic'] = foot if roof != 'flat' else 0.0
        out['slab'] = foot * floors
        if basement:   # the basement box is the foundation: slab + monolithic walls, waterproofed
            out['basement_wall'] = perimeter * hb
            out['basement_floor'] = foot
            out['waterproof'] = out['basement_wall'] + foot
            out['slab'] += foot                                # the slab over the basement
        else:
            out['strip_m'] = perimeter + part_len_1 / 2      # about half of the ground-floor partitions carry load
    out = {k: round(v, 2) for k, v in out.items()}
    s = pg.summary(rooms)
    out['info'] = {'length': round(L, 2), 'width': round(W, 2), 'height': round(h, 2), 'floors': floors,
                   'roof_type': roof, 'roof_pitch': pitch, 'gross_area': round(foot * floors, 2),
                   'spaces': s['spaces'], 'rooms': s['rooms'], 'rooms_area': s['area'], 'generated': generated,
                   'basement': bool(basement), 'basement_height': hb, 'basement_area': round(foot if basement else 0.0, 2)}
    out['rooms'] = per_room
    out['warnings'] = warnings
    return out


def complex_geometry(obj, p):
    """JK: every apartment type laid out room by room, times its count; common corridors; monolithic frame."""
    c = pg.complex_totals(p)
    h = float(getattr(obj, 'floor_height', None) or HEIGHT['complex'])
    Ls, Ws, n_sec, floors = c['section_length'], c['section_width'], p['sections'], p['floors']
    per_floor = {'floor': 0.0, 'finish': 0.0, 'tile': 0.0, 'window': 0.0, 'perim': 0.0, 'doors': 0, 'entrances': 0}
    types = []
    for a in p['apartments']:
        rooms = pg.apartment_rooms(a['rooms'], a['area'])
        tot, per_room = _rooms_totals(rooms, h)
        k = a['per_floor']
        for key in ('floor', 'finish', 'tile', 'window'):
            per_floor[key] += tot[key] * k
        per_floor['perim'] += sum(2 * (r['length'] + r['width']) for r in rooms) * k
        per_floor['doors'] += tot['doors'] * k
        per_floor['entrances'] += k
        types.append({**a, 'count': k * floors * n_sec, 'rooms_list': per_room})
    common = c['common_area']
    corr_len = common / CORRIDOR
    common_walls = max(0.0, 2 * (corr_len + CORRIDOR) * h - per_floor['entrances'] * DOOR_EXT)
    n = floors * n_sec
    sec_perim = 2 * (Ls + Ws)
    out = {
        'floor': (per_floor['floor'] + common) * n, 'ceiling': (per_floor['floor'] + common) * n,
        'finish': (per_floor['finish'] + common_walls) * n, 'wall_tile': per_floor['tile'] * n,
        'paint': (per_floor['finish'] - per_floor['tile'] + common_walls) * n,
        'envelope': max(0.0, sec_perim * h * floors - per_floor['window'] * floors - 2 * DOOR_EXT) * n_sec,
        'partitions': max(0.0, ((per_floor['perim'] + 2 * (corr_len + CORRIDOR) - sec_perim) / 2) * h
                          - (per_floor['doors'] + per_floor['entrances']) * DOOR_INT) * n,
        'roof': _roof(Ls, Ws, 'flat', 0) * n_sec, 'strip_m': 0.0,
        'slab': c['floor_area'] * n, 'frame': c['floor_area'] * n, 'raft': (Ls + 1) * (Ws + 1) * n_sec,
        'basement_wall': 0.0, 'basement_floor': 0.0, 'waterproof': 0.0,
        'window': per_floor['window'] * n, 'doors_int': float(per_floor['doors'] * n),
        'doors_ext': float(per_floor['entrances'] * n + n_sec), 'attic': 0.0,
    }
    basement = p.get('basement')
    hb = basement['height'] if basement else 0.0
    if basement:   # technical floor / parking under each section: monolithic walls, screed, painted walls, one more slab
        foot = Ls * Ws * n_sec
        out['basement_wall'] = sec_perim * hb * n_sec
        out['basement_floor'] = foot
        out['slab'] += foot
        out['frame'] += foot
        out['waterproof'] = out['basement_wall'] + out['raft']
    out = {k: round(v, 2) for k, v in out.items()}
    out['info'] = {'length': Ls, 'width': Ws, 'height': round(h, 2), 'floors': floors, 'sections': n_sec,
                   'roof_type': 'flat', 'roof_pitch': 0, 'gross_area': c['gross_area'], 'apartments': c['apartments'],
                   'rooms': c['rooms'], 'spaces': sum(len(x['rooms_list']) * x['count'] for x in types),
                   'rooms_area': round(per_floor['floor'] * n, 2), 'common_area': round(common * n, 2),
                   'common_pct': p['common_pct'], 'generated': False,
                   'basement': bool(basement), 'basement_height': hb, 'basement_area': round(Ls * Ws * n_sec if basement else 0.0, 2)}
    out['rooms'] = []
    out['apartment_types'] = [{'rooms': x['rooms'], 'area': x['area'], 'per_floor': x['per_floor'], 'count': x['count']} for x in types]
    out['warnings'] = []
    return out


ZONE_BASIS = {'walls': 'envelope', 'floor': 'floor', 'ceiling': 'ceiling', 'roof': 'roof', 'structure': 'slab'}


def zone_basis(obj_type, zone):
    if zone == 'walls' and obj_type == 'apartment':
        return 'finish'
    return ZONE_BASIS[zone]
