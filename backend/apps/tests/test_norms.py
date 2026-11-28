"""Built-in norms per object type, unit conversion into what sellers sell, and the norm priority order."""
import math
from types import SimpleNamespace as N
from unittest import mock

from apps.calculator.geometry import geometry
from apps.calculator.models import ConsumptionNorm
from apps.calculator.norms import ROOF_WASTE, pack_size, standard, to_offer_units
from apps.calculator.service import calculate

from .base import Base


class Units(Base):
    def test_packs_from_product_names(self):
        self.assertEqual(to_offer_units(100, 'kg', 'bag', 'Cement M400 50kg', 'cement'), (2, None))
        self.assertEqual(to_offer_units(101, 'kg', 'мешок', 'Цемент М400 50 кг', 'cement'), (3, None))
        self.assertEqual(to_offer_units(30, 'L', 'pcs', 'Facade paint 10L', 'paint'), (3, None))
        self.assertEqual(to_offer_units(100, 'kg', 'pcs', 'Gypsum plaster 30kg', 'plaster'), (4, None))
        self.assertEqual(to_offer_units(1.5, 't', 't', 'x'), (1.5, None))
        self.assertEqual(to_offer_units(2500, 'kg', 't', 'Cement', 'cement'), (2.5, None))

    def test_blocks_and_sheets_from_dimensions(self):
        self.assertEqual(to_offer_units(36, 'm3', 'pcs', 'Gas block 600x200x300', 'gasblock'), (1000, None))
        self.assertEqual(to_offer_units(30, 'm2', 'pcs', 'Гипсокартон 1200х2500х12,5 мм', 'drywall'), (10, None))
        self.assertAlmostEqual(pack_size('Plitka 40x40', 'm2'), 0.16)
        self.assertAlmostEqual(pack_size('Plitka 1.44 m2 karobka', 'm2'), 1.44)

    def test_category_default_is_flagged_as_an_assumption(self):
        self.assertEqual(to_offer_units(30, 'm2', 'pcs', 'Drywall 12.5mm', 'drywall'), (10, 3.0))

    def test_whole_units_are_never_fractional_and_divisible_ones_round_up(self):
        self.assertEqual(to_offer_units(37.7, 'bag', 'bag', 'x'), (38, None))
        self.assertEqual(to_offer_units(10.001, 'm2', 'm2', 'x'), (10.01, None))
        self.assertEqual(to_offer_units(5, 'L', 'kg', 'Paint', 'paint'), (None, None))   # not convertible


class ObjectNorms(Base):
    def test_each_object_type_has_its_own_norms(self):
        cats = lambda t, z: {n.category for n in standard(t, z)}
        self.assertNotIn('gasblock', cats('apartment', 'walls'))    # renovation: no masonry
        self.assertIn('gasblock', cats('house', 'walls'))
        self.assertEqual(standard('apartment', 'roof'), [])
        screed = lambda t: next(n for n in standard(t, 'floor') if n.key == 'floor_screed').per_m2
        self.assertAlmostEqual(screed('apartment'), 0.04 * 410 * 1.03, places=2)
        self.assertAlmostEqual(screed('house'), 0.05 * 410 * 1.03, places=2)
        plaster = lambda t: next(n for n in standard(t, 'walls') if n.key == 'wall_plaster').per_m2
        self.assertLess(plaster('apartment'), plaster('house'))

    def test_bases_per_type(self):
        h = geometry(N(type='house', area=216, floors=2, rooms=4, length=12, width=9, floor_height=2.8, roof_type='hip', roof_pitch=30))
        self.assertGreater(h['envelope'], 0); self.assertGreater(h['partitions'], 0)
        self.assertAlmostEqual(h['roof'], 13 * 10 / math.cos(math.radians(30)), places=1)
        c = geometry(N(type='complex', area=5000, floors=9, rooms=0))
        self.assertEqual(c['info']['roof_type'], 'flat')


class Rooms(Base):
    """Every room counts: its type decides windows and tiles, its size the areas."""
    ROOMS = {'rooms': [{'type': 'kitchen', 'floor': 1, 'length': 4, 'width': 3}, {'type': 'bathroom', 'floor': 1, 'length': 2, 'width': 2},
                       {'type': 'bedroom', 'floor': 1, 'length': 4, 'width': 4}, {'type': 'hall', 'floor': 1, 'length': 3, 'width': 2}]}

    def test_rooms_drive_floor_walls_and_tiles(self):
        g = geometry(N(type='apartment', area=50, floors=1, rooms=1, program=self.ROOMS))
        self.assertFalse(g['info']['generated'])
        self.assertEqual((g['info']['rooms'], g['info']['spaces']), (1, 4))
        self.assertAlmostEqual(g['floor'], 12 + 4 + 16 + 6)
        bath = 2 * 4 * 2.7 - 1.6                              # to the ceiling, minus its door
        apron = 0.6 * 4
        self.assertAlmostEqual(g['wall_tile'], bath + apron, places=2)
        kitchen = 14 * 2.7 - 12 / 8 - 1.6
        bedroom = 16 * 2.7 - 16 / 8 - 1.6
        hall = 10 * 2.7 - 0.9 * 2.1                           # the entrance door
        self.assertAlmostEqual(g['finish'], kitchen + bath + bedroom + hall - 3 * 1.6, places=2)
        self.assertAlmostEqual(g['paint'], g['finish'] - g['wall_tile'], places=2)

    def test_rooms_larger_than_the_plan_are_flagged(self):
        big = {'rooms': [{'type': 'living', 'floor': 1, 'length': 20, 'width': 10}]}
        g = geometry(N(type='house', area=100, floors=1, rooms=1, length=10, width=10, program=big))
        self.assertEqual(g['warnings'][0]['code'], 'rooms_exceed_plan')

    def test_program_is_validated_and_saved(self):
        from apps.calculator.views import parse_object
        base = dict(type='house', area=100, floors=2, rooms=1, city='Tashkent')
        ok = parse_object({**base, 'program': {'rooms': [{'type': 'kitchen', 'floor': 2, 'length': 3, 'width': 3}] * 2}})
        self.assertEqual(len(ok['program']['rooms']), 2)
        self.assertEqual(ok['rooms'], 0)                      # a kitchen is not a "room"
        for bad in ({'rooms': [{'type': 'pool', 'floor': 1, 'length': 3, 'width': 3}]},
                    {'rooms': [{'type': 'kitchen', 'floor': 3, 'length': 3, 'width': 3}]},
                    {'rooms': [{'type': 'kitchen', 'floor': 1, 'length': 'nan', 'width': 3}]}, {'rooms': []}, 'x'):
            self.assertIsNone(parse_object({**base, 'program': bad}), bad)


class Complex(Base):
    def setUp(self):
        super().setUp()
        self.enable('complex_object')

    MIX = {'sections': 2, 'floors': 9, 'apartments': [{'rooms': 1, 'area': 42, 'per_floor': 2}, {'rooms': 2, 'area': 62, 'per_floor': 3},
                                                      {'rooms': 3, 'area': 85, 'per_floor': 2}]}

    def parsed(self, **mix):
        from apps.calculator.views import parse_object
        return parse_object(dict(type='complex', area=100, floors=2, rooms=0, city='Tashkent', program={**self.MIX, **mix}))

    def test_jk_is_computed_from_its_apartments(self):
        p = self.parsed()
        flats = 2 * 42 + 3 * 62 + 2 * 85
        self.assertAlmostEqual(float(p['area']), flats / 0.85 * 9 * 2, places=0)   # 15% common areas
        self.assertEqual((p['floors'], p['rooms']), (9, (2 * 1 + 3 * 2 + 2 * 3) * 9 * 2))
        g = geometry(N(**p))
        self.assertEqual(g['info']['apartments'], 7 * 9 * 2)
        self.assertEqual([a['count'] for a in g['apartment_types']], [36, 54, 36])
        self.assertAlmostEqual(g['slab'], float(p['area']), places=0)
        self.assertGreater(g['raft'], 0)

    def test_more_apartments_cost_proportionally_more(self):
        small, big = geometry(N(**self.parsed(sections=1))), geometry(N(**self.parsed(sections=2)))
        for k in ('floor', 'finish', 'envelope', 'slab'):
            self.assertAlmostEqual(big[k], 2 * small[k], delta=small[k] * 0.01, msg=k)

    def test_jk_mix_is_validated(self):
        for bad in (dict(floors=1), dict(sections=0), dict(apartments=[]), dict(apartments=[{'rooms': 9, 'area': 50, 'per_floor': 1}]),
                    dict(apartments=[{'rooms': 1, 'area': 5, 'per_floor': 1}]), dict(common_pct=60)):
            self.assertIsNone(self.parsed(**bad), bad)


class Calculation(Base):
    def setUp(self):
        super().setUp()
        self.s = self.seller(delivery=0)
        self.offer(self.s, price=62000, stock=100000, cat='cement', name='Cement M400 50kg')
        self.offer(self.s, price=38000, stock=100000, cat='gasblock', name='Gas block 600x200x300')
        self.offer(self.s, price=420000, stock=100000, cat='paint', name='Paint 10L')
        self.obj = N(type='house', area=216, floors=2, rooms=4, city='Tashkent', length=12, width=9, floor_height=2.8,
                     roof_type='gable', roof_pitch=30)

    def lines(self, zones, obj=None):
        with mock.patch('apps.ai.service.complete', side_effect=AssertionError('AI must not be asked')):
            return calculate(obj or self.obj, zones)['lines']

    def test_built_in_norms_need_no_ai_and_explain_each_line(self):
        g = geometry(self.obj)
        block = next(l for l in self.lines(['walls']) if l['key'] == 'wall_block')
        need = g['envelope'] * 0.315
        self.assertEqual(block['basis'], 'envelope')
        self.assertEqual(block['qty'], str(math.ceil(need / 0.036 - 1e-9)))     # blocks of 0.036 m3
        self.assertEqual(block['need_unit'], 'm3')
        self.assertTrue(block['norm_reviewed'] and block['norm_source'] == 'standard')
        self.assertIn('uz', block['notes'])

    def test_bags_for_screed(self):
        g = geometry(self.obj)
        screed = next(l for l in self.lines(['floor']) if l['key'] == 'floor_screed')
        self.assertEqual(screed['qty'], str(math.ceil(g['floor'] * 0.05 * 410 * 1.03 / 50)))
        self.assertEqual(screed['best']['line_total'], f"{int(screed['qty']) * 62000}.00")

    def test_roof_waste_depends_on_the_roof_shape(self):
        self.offer(self.s, price=85000, stock=100000, cat='roofing', name='Metal roof tile')
        Product = self.s.offers.first().product.__class__
        Product.objects.filter(name='Metal roof tile').update(unit='m2')
        for roof in ('gable', 'hip', 'mono', 'flat'):
            o = N(**{**vars(self.obj), 'roof_type': roof})
            ln = self.lines(['roof'], o)[0]
            self.assertAlmostEqual(float(ln['need']), geometry(o)['roof'] * ROOF_WASTE[roof], places=1)

    def test_staff_norm_overrides_the_built_in_one(self):
        cat = self.category('gasblock')
        ConsumptionNorm.objects.create(object_type='house', zone='walls', category=cat, per_m2=10, unit='pcs', source='staff')
        block = [l for l in self.lines(['walls']) if l['category'] == 'gasblock']
        self.assertEqual(len(block), 1)
        self.assertEqual(block[0]['norm_source'], 'staff')
        self.assertEqual(block[0]['qty'], str(math.ceil(geometry(self.obj)['envelope'] * 10)))

    def test_unreviewed_ai_norm_does_not_replace_a_built_in_one(self):
        ConsumptionNorm.objects.create(object_type='house', zone='walls', category=self.category('gasblock'), per_m2='0.04',
                                       unit='pcs', source='demo')
        self.assertTrue(all(l['norm_source'] == 'standard' for l in self.lines(['walls'])))

    def test_apartment_has_no_masonry_and_no_roof(self):
        apt = N(type='apartment', area=60, floors=1, rooms=2, city='Tashkent')
        keys = {l['key'] for l in self.lines(['walls', 'roof'], apt)}
        self.assertNotIn('wall_block', keys)
        self.assertIn('wall_paint', keys)


class Export(Base):
    BODY = dict(type='house', rooms=4, city='Tashkent', area=240, floors=2, length=12, width=10, floor_height=3,
                roof_type='hip', roof_pitch=30, zones=['walls', 'floor'], lang='uz')

    def setUp(self):
        super().setUp()
        s = self.seller(delivery=0)
        self.offer(s, price=62000, stock=100000, cat='cement', name='Cement M400 50kg')

    def post(self, **kw):
        return self.api.post('/api/v1/calculate/export', {**self.BODY, **kw}, format='json')

    def test_pdf_has_the_table_from_a_server_side_calculation(self):
        import io
        from pypdf import PdfReader
        r = self.post(format='pdf', goods_total='1')          # totals from the browser are ignored
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/pdf')
        self.assertIn('attachment; filename="BMG-smeta-house-', r['Content-Disposition'])
        text = ''.join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
        self.assertIn('Qurilish materiallari smetasi', text)
        self.assertIn('Cement M400 50kg', text)
        self.assertIn('62 000', text)

    def test_word_file_is_a_valid_docx_with_the_logo(self):
        import io
        import zipfile
        r = self.post(format='docx', lang='ru')
        self.assertEqual(r.status_code, 200)
        z = zipfile.ZipFile(io.BytesIO(r.content))
        self.assertIn('word/media/logo.png', z.namelist())
        doc = z.read('word/document.xml').decode()
        self.assertIn('Смета строительных материалов', doc)
        self.assertIn('Cement M400 50kg', doc)

    def test_bad_input(self):
        for bad in (dict(format='exe'), dict(format='pdf', type='castle'), dict(format='pdf', zones=['moon']), dict(format='pdf', zones=[])):
            self.assertEqual(self.post(**bad).status_code, 400, bad)


class Basement(Base):
    """A basement is floor 0 of a house (its own rooms, no windows) or a technical floor under each JK section."""
    def setUp(self):
        super().setUp()
        self.enable('complex_object')

    HOUSE = dict(type='house', area=216, floors=2, rooms=4, city='Tashkent', length=12, width=9, floor_height=2.8,
                 roof_type='gable', roof_pitch=30)

    def parsed(self, program):
        from apps.calculator.views import parse_object
        return parse_object({**self.HOUSE, 'program': program})

    def test_house_basement_replaces_the_strip_foundation(self):
        no, yes = geometry(N(**self.parsed({}))), geometry(N(**self.parsed({'basement': {'height': 2.6}})))
        self.assertGreater(no['strip_m'], 0)
        self.assertEqual((yes['strip_m'], yes['basement_wall'], yes['basement_floor']), (0, round(42 * 2.6, 2), 108))
        self.assertAlmostEqual(yes['waterproof'], 42 * 2.6 + 108, places=1)
        self.assertEqual(yes['slab'], no['slab'] + 108)                      # + the slab over the basement
        self.assertTrue(any(r['floor'] == 0 for r in yes['rooms']))         # typical basement rooms were added
        self.assertGreater(yes['floor'], no['floor'])

    def test_basement_rooms_have_their_own_height_and_no_windows(self):
        rooms = [{'type': 'living', 'floor': 0, 'length': 5, 'width': 4}, {'type': 'living', 'floor': 1, 'length': 5, 'width': 4}]
        g = geometry(N(**self.parsed({'basement': {'height': 2.2}, 'rooms': rooms})))
        down, up = g['rooms']
        self.assertAlmostEqual(down['walls'], 18 * 2.2 - 1.6, places=2)       # no window below ground
        self.assertAlmostEqual(up['walls'], 18 * 2.8 - 20 / 8 - 1.6, places=2)

    def test_floor_zero_needs_a_basement_and_heights_are_checked(self):
        r0 = [{'type': 'storage', 'floor': 0, 'length': 3, 'width': 3}]
        self.assertIsNone(self.parsed({'rooms': r0}))
        self.assertIsNone(self.parsed({'basement': {'height': 9}}))
        self.assertIsNotNone(self.parsed({'basement': {'height': 2.4}, 'rooms': r0}))
        from apps.calculator.views import parse_object
        apt = parse_object({**self.HOUSE, 'type': 'apartment', 'program': {'basement': {'height': 2.5}, 'rooms': r0}})
        self.assertIsNone(apt)                                                # a flat has no basement

    def test_jk_basement(self):
        from apps.calculator.views import parse_object
        mix = {'sections': 2, 'floors': 9, 'apartments': [{'rooms': 2, 'area': 62, 'per_floor': 4}]}
        no = geometry(N(**parse_object(dict(type='complex', area=100, floors=2, rooms=0, city='T', program=mix))))
        yes = geometry(N(**parse_object(dict(type='complex', area=100, floors=2, rooms=0, city='T', program={**mix, 'basement': {'height': 3}}))))
        foot = no['info']['length'] * no['info']['width'] * 2
        self.assertAlmostEqual(yes['basement_floor'], foot, places=0)
        self.assertAlmostEqual(yes['slab'], no['slab'] + foot, places=0)
        self.assertAlmostEqual(yes['waterproof'], yes['basement_wall'] + yes['raft'], places=1)
        self.assertEqual(no['basement_wall'], 0)

    def test_basement_lines_in_the_estimate(self):
        s = self.seller(delivery=0)
        for cat, name, unit in (('concrete', 'Concrete M300', 'm3'), ('waterproofing', 'Membrane roll 10 m2', 'pcs')):
            self.offer(s, price=1000, stock=10 ** 7, cat=cat, name=name)
        from apps.catalog.models import Product
        Product.objects.filter(name='Concrete M300').update(unit='m3')
        res = calculate(N(**self.parsed({'basement': {'height': 2.5}})), ['structure'])
        keys = {l['key']: l for l in res['lines']}
        self.assertIn('basement_wall_concrete', keys)
        self.assertNotIn('strip_concrete', keys)
        wp = keys['basement_waterproofing']
        self.assertEqual(wp['qty'], str(math.ceil(float(wp['need']) / 10)))  # rolls of 10 m2
        self.assertTrue(res['geometry']['basement'])


class Coverage(Base):
    """Windows, doors, attic insulation, sand and gravel are part of a house estimate when the catalog sells them."""
    def test_house_has_openings_insulation_sand_gravel(self):
        s = self.seller()
        for cat in ('window', 'door', 'insulation', 'sand', 'gravel', 'cement', 'concrete', 'rebar'):
            self.offer(s, price=1000, stock=10 ** 6, cat=cat, name=f'{cat} x')
        body = dict(type='house', area=150, floors=1, rooms=4, city='Tashkent', length=12, width=10, floor_height=2.8,
                    roof_type='gable', roof_pitch=30, zones=['walls', 'floor', 'roof', 'structure'])
        r = self.api.post('/api/v1/calculate/preview', body, format='json').json()
        keys = {ln['key'] for ln in r['lines']}
        self.assertTrue({'windows', 'doors_interior', 'doors_entrance', 'attic_insulation', 'floor_sand', 'strip_gravel'} <= keys, keys)
        doors = next(ln for ln in r['lines'] if ln['key'] == 'doors_entrance')
        self.assertEqual(doors['need'], '1')
        win = next(ln for ln in r['lines'] if ln['key'] == 'windows')
        self.assertGreater(float(win['need']), 5)

    def test_apartment_gets_interior_doors_only(self):
        s = self.seller()
        self.offer(s, price=1000, stock=10 ** 6, cat='door', name='door x')
        self.offer(s, price=1000, stock=10 ** 6, cat='window', name='window x')
        r = self.api.post('/api/v1/calculate/preview', dict(type='apartment', area=70, floors=1, rooms=3, city='Tashkent',
                                                            zones=['walls']), format='json').json()
        keys = {ln['key'] for ln in r['lines']}
        self.assertIn('doors_interior', keys)
        self.assertNotIn('windows', keys)
