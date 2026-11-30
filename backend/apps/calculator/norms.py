"""Built-in consumption norms per object type, and conversion of a needed amount into the units a seller sells in.

Every norm is per 1 m2 of a named *basis* (see geometry.py) and already includes the usual waste. The derivations are in
the `why` strings, so staff can check each figure; a staff-edited or reviewed DB norm for the same object type, zone and
category always wins over these (service.norms_for).

Base units: m3 (aerated block, concrete), pcs (brick), kg (cement, plaster, rebar), L (paint), m2 (tile, drywall, roofing).
"""
import math
import re
from dataclasses import dataclass, field

# ---- material constants (sources: ShNQ 3.03.01 / SP 70.13330, SP 71.13330, manufacturers' data sheets)
SCREED_CEMENT_KG_M3 = 410      # cement M400 per 1 m3 of M150 cement-sand screed (1:3)
MORTAR_CEMENT_KG_M3 = 330      # cement M400 per 1 m3 of M100 masonry mortar (1:4)
HALF_BRICK_PCS_M2 = 51         # single brick 250x120x65 in a 120 mm wall, joints deducted
HALF_BRICK_MORTAR_M3_M2 = 0.023
GYPSUM_PLASTER_KG_M2_MM = 0.85  # gypsum plaster: 8.5 kg/m2 per 10 mm layer
PAINT_L_M2_COAT = 0.14         # water-based interior paint, per coat
FACADE_PAINT_L_M2_COAT = 0.20  # facade paint on plaster/block, per coat
ROOF_WASTE = {'gable': 1.10, 'hip': 1.20, 'mono': 1.07, 'flat': 1.15}   # cuts / overlaps by roof shape


@dataclass(frozen=True)
class Norm:
    key: str            # unique per object type + zone
    category: str       # catalog category slug
    basis: str          # envelope | partitions | finish | floor | ceiling | roof
    per_m2: float       # base units per 1 m2 of basis, waste included
    unit: str           # base unit
    note: dict = field(default_factory=dict)   # uz / ru / en purpose of the line
    why: str = ''       # derivation, for staff


def _n(uz, ru, en):
    return {'uz': uz, 'ru': ru, 'en': en}


def _walls(plaster_mm, masonry):
    out = []
    if masonry:
        out += [
            Norm('wall_block', 'gasblock', 'envelope', round(0.30 * 1.05, 4), 'm3',
                 _n('Tashqi devor, gazoblok D500, 300 mm', 'Наружные стены, газоблок D500, 300 мм', 'External walls, aerated block D500, 300 mm'),
                 '0.30 m3 of masonry per m2 of net wall (openings deducted) + 5% waste'),
            Norm('partition_brick', 'brick', 'partitions', round(HALF_BRICK_PCS_M2 * 1.05, 2), 'pcs',
                 _n('Ichki to‘siqlar, g‘isht 120 mm', 'Перегородки, кирпич 120 мм', 'Partitions, brick 120 mm'),
                 '51 bricks per m2 of half-brick wall + 5% waste'),
            Norm('partition_mortar', 'cement', 'partitions', round(HALF_BRICK_MORTAR_M3_M2 * MORTAR_CEMENT_KG_M3 * 1.03, 2), 'kg',
                 _n('To‘siqlar uchun qorishma (sement)', 'Раствор для перегородок (цемент)', 'Partition mortar (cement)'),
                 '0.023 m3 of M100 mortar per m2 x 330 kg cement per m3 + 3% waste'),
            Norm('partition_sand', 'sand', 'partitions', round(HALF_BRICK_MORTAR_M3_M2 * MORTAR_SAND_M3_M3 * 1.03, 4), 'm3',
                 _n('To‘siqlar qorishmasi uchun qum', 'Песок для раствора перегородок', 'Partition mortar sand'),
                 '0.023 m3 of mortar per m2 x 1.05 m3 sand per m3 + 3% waste'),
            Norm('facade_paint', 'paint', 'envelope', round(FACADE_PAINT_L_M2_COAT * 2 * 1.05, 3), 'L',
                 _n('Fasad bo‘yog‘i, 2 qatlam', 'Фасадная краска, 2 слоя', 'Facade paint, 2 coats'),
                 '0.20 L/m2 per coat x 2 coats + 5% waste'),
        ]
    out += [
        Norm('wall_plaster', 'plaster', 'finish', round(GYPSUM_PLASTER_KG_M2_MM * plaster_mm * 1.05, 2), 'kg',
             _n(f'Ichki suvoq, gipsli, {plaster_mm} mm', f'Штукатурка гипсовая, {plaster_mm} мм', f'Gypsum plaster, {plaster_mm} mm'),
             f'8.5 kg/m2 per 10 mm x {plaster_mm} mm + 5% waste'),
        Norm('wall_tile', 'tile', 'wall_tile', 1.10, 'm2',
             _n('Devor kafeli: hammom, hojatxona, oshxona fartugi', 'Плитка на стены: санузлы, фартук кухни',
                'Wall tile: bathrooms, toilet, kitchen splashback'),
             '1 m2 + 10% for cutting around pipes and corners'),
        Norm('wall_paint', 'paint', 'paint', round(PAINT_L_M2_COAT * 2 * 1.05, 3), 'L',
             _n('Devor bo‘yog‘i, 2 qatlam', 'Краска для стен, 2 слоя', 'Wall paint, 2 coats'),
             '0.14 L/m2 per coat x 2 coats + 5% waste'),
    ]
    return out


SCREED_SAND_M3_M3 = 1.05      # sand per 1 m3 of 1:3 cement-sand screed (sand fills the volume, cement the voids)
MORTAR_SAND_M3_M3 = 1.05
GRAVEL_BED_M = 0.10           # crushed-stone bed under a strip foundation 400 mm wide / under a basement slab


def _floor(screed_mm):
    return [
        Norm('floor_sand', 'sand', 'floor', round(screed_mm / 1000 * SCREED_SAND_M3_M3 * 1.03, 4), 'm3',
             _n(f'Styajka uchun qum ({screed_mm} mm)', f'Песок для стяжки ({screed_mm} мм)', f'Screed sand ({screed_mm} mm)'),
             f'{screed_mm} mm screed x 1.05 m3 sand per m3 + 3% waste'),
        Norm('floor_screed', 'cement', 'floor', round(screed_mm / 1000 * SCREED_CEMENT_KG_M3 * 1.03, 2), 'kg',
             _n(f'Pol styajkasi {screed_mm} mm (sement)', f'Стяжка пола {screed_mm} мм (цемент)', f'Floor screed {screed_mm} mm (cement)'),
             f'{screed_mm} mm of M150 screed x 410 kg cement per m3 + 3% waste'),
        Norm('floor_tile', 'tile', 'floor', 1.08, 'm2',
             _n('Pol plitkasi (to‘g‘ri terish)', 'Плитка на пол (прямая укладка)', 'Floor tile (straight laying)'),
             '1 m2 + 8% for cutting and breakage'),
    ]


CEILING = [
    Norm('ceiling_drywall', 'drywall', 'ceiling', 1.10, 'm2',
         _n('Gipsokarton shift', 'Потолок из гипсокартона', 'Drywall ceiling'), '1 m2 + 10% for cutting'),
    Norm('ceiling_paint', 'paint', 'ceiling', round(PAINT_L_M2_COAT * 2 * 1.05, 3), 'L',
         _n('Shift bo‘yog‘i, 2 qatlam', 'Краска для потолка, 2 слоя', 'Ceiling paint, 2 coats'), '0.14 L/m2 per coat x 2 + 5%'),
]
ROOF = [
    Norm('roof_cover', 'roofing', 'roof', 1.0, 'm2',
         _n('Tom qoplamasi', 'Кровельное покрытие', 'Roof covering'),
         'real slope area incl. 0.5 m eaves; waste by shape: gable 10%, hip 20%, mono 7%, flat 15%'),
    Norm('attic_insulation', 'insulation', 'attic', 1.05, 'm2',
         _n('Cherdak issiqlik izolyatsiyasi, mineral paxta 150 mm', 'Утепление чердачного перекрытия, минвата 150 мм',
            'Attic floor insulation, mineral wool 150 mm'),
         '1 m2 of 150 mm slabs per m2 of attic floor + 5% cutting'),
]
OPENINGS = [
    Norm('windows', 'window', 'window', 1.0, 'm2',
         _n('Derazalar (plastik, 2 kamerali)', 'Окна (ПВХ, двухкамерный стеклопакет)', 'Windows (PVC, double glazed)'),
         'glazing = 1/8 of living-room and kitchen floor (natural light, ShNQ 2.08.01)'),
    Norm('doors_interior', 'door', 'doors_int', 1.0, 'pcs',
         _n('Ichki eshiklar', 'Межкомнатные двери', 'Interior doors'), 'one door per room except halls'),
    Norm('doors_entrance', 'door', 'doors_ext', 1.0, 'pcs',
         _n('Kirish eshigi', 'Входная дверь', 'Entrance door'), 'one per house / apartment entrance and section'),
]

def _structure(kind):
    concrete = lambda key, basis, per, uz, ru, en, why: Norm(key, 'concrete', basis, round(per * 1.02, 4), 'm3', _n(uz, ru, en),
                                                              why + ' + 2% losses')
    steel = lambda key, basis, per, uz, ru, en, why: Norm(key, 'rebar', basis, round(per * 1.05, 2), 'kg', _n(uz, ru, en),
                                                           why + ' + 5% laps and offcuts')
    wall_t = 0.3 if kind == 'house' else 0.4
    basement = [
        concrete('basement_wall_concrete', 'basement_wall', wall_t, f'Podval devorlari, monolit {int(wall_t * 1000)} mm (beton)',
                 f'Стены подвала, монолит {int(wall_t * 1000)} мм (бетон)', f'Basement walls, monolithic {int(wall_t * 1000)} mm (concrete)',
                 f'{wall_t} m3 per m2 of wall'),
        steel('basement_wall_rebar', 'basement_wall', wall_t * 80, 'Podval devorlari armaturasi', 'Арматура стен подвала',
              'Basement wall rebar', f'80 kg per m3 x {wall_t} m3/m2'),
        Norm('basement_waterproofing', 'waterproofing', 'waterproof', 2.3, 'm2',
             _n('Podval gidroizolyatsiyasi, 2 qatlam', 'Гидроизоляция подвала, 2 слоя', 'Basement waterproofing, 2 layers'),
             '2 layers of membrane per m2 of wall and floor + 15% overlaps'),
    ]
    if kind == 'house':
        return basement + [
            concrete('basement_slab_concrete', 'basement_floor', 0.25, 'Podval plitasi 250 mm (beton)', 'Плита подвала 250 мм (бетон)',
                     'Basement slab 250 mm (concrete)', '0.25 m3 per m2'),
            steel('basement_slab_rebar', 'basement_floor', 0.25 * 100, 'Podval plitasi armaturasi', 'Арматура плиты подвала',
                  'Basement slab rebar', '100 kg per m3 x 0.25 m3/m2'),
            concrete('strip_concrete', 'strip_m', 0.4 * 1.2, 'Lenta poydevor 400×1200 mm (beton)', 'Ленточный фундамент 400×1200 мм (бетон)',
                     'Strip foundation 400×1200 mm (concrete)', '0.4 m x 1.2 m = 0.48 m3 per running metre'),
            steel('strip_rebar', 'strip_m', 0.48 * 60, 'Poydevor armaturasi', 'Арматура фундамента', 'Foundation rebar',
                  '60 kg of rebar per m3 of strip foundation x 0.48 m3/m'),
            Norm('strip_gravel', 'gravel', 'strip_m', round(0.4 * GRAVEL_BED_M * 1.05, 4), 'm3',
                 _n('Poydevor ostiga shag‘al 100 mm', 'Щебёночная подушка под фундамент 100 мм', 'Gravel bed under foundation 100 mm'),
                 '0.4 m wide x 0.1 m bed per running metre + 5% compaction'),
            concrete('slab_concrete', 'slab', 0.2, 'Monolit orayopma 200 mm (beton)', 'Монолитное перекрытие 200 мм (бетон)',
                     'Monolithic floor slab 200 mm (concrete)', '0.2 m3 per m2 of slab'),
            steel('slab_rebar', 'slab', 0.2 * 100, 'Orayopma armaturasi', 'Арматура перекрытия', 'Slab rebar',
                  '100 kg per m3 of slab x 0.2 m3/m2'),
        ]
    return basement + [
        concrete('raft_concrete', 'raft', 0.8, 'Plita poydevor 800 mm (beton)', 'Фундаментная плита 800 мм (бетон)',
                 'Raft foundation 800 mm (concrete)', '0.8 m3 per m2 of raft'),
        steel('raft_rebar', 'raft', 0.8 * 90, 'Plita poydevor armaturasi', 'Арматура фундаментной плиты', 'Raft rebar',
              '90 kg per m3 x 0.8 m3/m2'),
        concrete('slab_concrete', 'slab', 0.2, 'Monolit orayopmalar 200 mm (beton)', 'Монолитные перекрытия 200 мм (бетон)',
                 'Monolithic slabs 200 mm (concrete)', '0.2 m3 per m2 of floor'),
        steel('slab_rebar', 'slab', 0.2 * 100, 'Orayopma armaturasi', 'Арматура перекрытий', 'Slab rebar',
              '100 kg per m3 x 0.2 m3/m2'),
        concrete('frame_concrete', 'frame', 0.12, 'Ustun, devor, zinapoyalar (beton)', 'Колонны, стены, лестницы (бетон)',
                 'Columns, walls, stairs (concrete)', '0.12 m3 per m2 of gross floor area (monolithic frame)'),
        steel('frame_rebar', 'frame', 0.12 * 150, 'Karkas armaturasi', 'Арматура каркаса', 'Frame rebar',
              '150 kg per m3 x 0.12 m3/m2'),
    ]


# JK basement (technical floor / parking): a screed and painted walls; a house basement is finished room by room instead
BASEMENT_SCREED = Norm('basement_screed', 'cement', 'basement_floor', round(0.05 * SCREED_CEMENT_KG_M3 * 1.03, 2), 'kg',
                       _n('Podval poli styajkasi 50 mm', 'Стяжка пола подвала 50 мм', 'Basement floor screed 50 mm'),
                       '50 mm of M150 screed x 410 kg cement per m3 + 3% waste')
BASEMENT_PAINT = Norm('basement_paint', 'paint', 'basement_wall', round(PAINT_L_M2_COAT * 2 * 1.05, 3), 'L',
                      _n('Podval devorlari bo‘yog‘i', 'Покраска стен подвала', 'Basement wall paint'), '0.14 L/m2 per coat x 2 + 5%')

STANDARD = {
    # an apartment is a renovation: existing structure, no masonry, thinner screed and plaster, no roof
    'apartment': {'walls': _walls(10, masonry=False) + [OPENINGS[1]], 'floor': _floor(40), 'ceiling': CEILING, 'roof': []},
    'house': {'walls': _walls(15, masonry=True) + OPENINGS, 'floor': _floor(50), 'ceiling': CEILING, 'roof': ROOF,
              'structure': _structure('house')},
    'complex': {'walls': _walls(15, masonry=True) + OPENINGS + [BASEMENT_PAINT], 'floor': _floor(50) + [BASEMENT_SCREED], 'ceiling': CEILING, 'roof': ROOF,
                'structure': _structure('complex')},
}


def standard(obj_type, zone):
    return STANDARD.get(obj_type, STANDARD['house']).get(zone, [])


# ---- units --------------------------------------------------------------------------------------------------------
UNIT_ALIASES = {
    'm2': ('m2', 'm²', 'м2', 'м²', 'kv.m', 'kvm', 'кв.м', 'квм', 'sqm', 'кв. м'),
    'm3': ('m3', 'm³', 'м3', 'м³', 'kub', 'куб', 'cbm', 'куб.м'),
    'kg': ('kg', 'кг', 'kilogram', 'килограмм'),
    't': ('t', 'т', 'tn', 'тн', 'tonna', 'тонна', 'ton', 'tonne'),
    'L': ('l', 'л', 'litr', 'литр', 'liter', 'litre', 'ltr'),
    'pcs': ('pcs', 'pc', 'шт', 'шт.', 'dona', 'piece', 'pieces', 'ед', 'unit'),
    'pack': ('bag', 'мешок', 'meshok', 'qop', 'can', 'банка', 'ведро', 'bucket', 'chelak', 'pack', 'упак', 'упаковка',
             'qadoq', 'sheet', 'лист', 'list', 'roll', 'рулон', 'rulon', 'box', 'коробка', 'karobka'),
}
_ALIAS = {a: k for k, al in UNIT_ALIASES.items() for a in al}


def norm_unit(u):
    u = (u or '').strip().lower().rstrip('.')
    return _ALIAS.get(u, _ALIAS.get(u + '.', u))


NUM = r'(\d+(?:[.,]\d+)?)'
_SEP = r'\s*[x×х*]\s*'
_DIMS = re.compile(NUM + _SEP + NUM + r'(?:' + _SEP + NUM + r')?\s*(mm|мм|cm|см|m|м)?(?![a-zа-я²³0-9])', re.I)
_AMOUNT = {
    'kg': re.compile(NUM + r'\s*(kg|кг)(?![a-zа-я])', re.I),
    'L': re.compile(NUM + r'\s*(l|л|ltr|litr|литр)(?![a-zа-я])', re.I),
    'm2': re.compile(NUM + r'\s*(m2|м2|m²|м²)', re.I),
    'm3': re.compile(NUM + r'\s*(m3|м3|m³|м³)', re.I),
}
# typical pack when the product name does not say it (stated in the line note as an assumption)
DEFAULT_PACK = {('cement', 'kg'): 50.0, ('drywall', 'm2'): 3.0}   # 50 kg bag; 1200 x 2500 mm sheet
USEFUL = {'roofing': 0.92}     # useful (covering) share of a sheet after overlaps


def _f(s):
    return float(s.replace(',', '.'))


def _dims_m(name):
    m = _DIMS.search(name or '')
    if not m:
        return None
    vals = [_f(v) for v in m.groups()[:3] if v]
    unit = (m.group(4) or '').lower()
    if unit in ('mm', 'мм') or (not unit and max(vals) > 100):
        k = 0.001
    elif unit in ('cm', 'см') or (not unit and max(vals) >= 10):
        k = 0.01
    else:
        k = 1.0
    return [v * k for v in vals]


def pack_size(name, base_unit, category=''):
    """How many base units one sold piece/pack holds, from the product name; None when it cannot be told."""
    name = name or ''
    if base_unit in _AMOUNT:
        m = _AMOUNT[base_unit].search(name)
        if m and _f(m.group(1)) > 0:
            return _f(m.group(1))
    if base_unit in ('m2', 'm3'):
        d = _dims_m(name)
        if d and base_unit == 'm3' and len(d) == 3:
            return d[0] * d[1] * d[2]
        if d and base_unit == 'm2':
            two = sorted(d, reverse=True)[:2]   # a sheet/tile: the two largest sides (the third is thickness)
            return two[0] * two[1] * USEFUL.get(category, 1.0)
    return DEFAULT_PACK.get((category, base_unit))


def to_offer_units(need, base_unit, offer_unit, product_name, category=''):
    """Convert a needed base amount into whole units of an offer. Returns (qty, assumed_pack) or (None, None)."""
    b, o = norm_unit(base_unit), norm_unit(offer_unit)
    if need <= 0:
        return 0, None
    if o == b or not o:
        return (round_up(need) if b in DIVISIBLE else math.ceil(need - 1e-9)), None
    if b == 'kg' and o == 't':
        return round_up(need / 1000), None
    if o in ('pcs', 'pack'):
        size = pack_size(product_name, b, category)
        if size and size > 0:
            assumed = pack_size(product_name, b, '') is None   # the category default was used, not the name
            return math.ceil(need / size - 1e-9), (round(size, 4) if assumed else None)
    return None, None


DIVISIBLE = ('m2', 'm3', 't')   # sold in fractions; everything else (pcs, bags, kg, L) in whole units


def round_up(x, step=0.01):
    """Divisible units (m2, m3, t): round up to 2 decimals so the order never falls short."""
    return round(math.ceil(x / step - 1e-9) * step, 2) if x > 0 else 0
