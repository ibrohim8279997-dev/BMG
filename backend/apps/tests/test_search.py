"""One search for every spelling: Cyrillic/Latin, uz/ru/en words, marks with spaces or dashes, typos."""
from decimal import Decimal

from apps.catalog.models import Product
from apps.catalog.text import dedupe_key, normalize, uz_to_cyrillic

from .base import Base


class Text(Base):
    def test_spellings_fold_together(self):
        same = ['Цемент М-400, 50 кг', 'sement m400 50kg', 'Cement M 400 (50 kg)', 'ЦЕМЕНТ м400 50кг']
        self.assertEqual(len({normalize(s) for s in same}), 1)
        self.assertEqual(normalize('Кирпич'), normalize('g‘isht'))
        self.assertEqual(normalize('Песок'), normalize('qum'))
        self.assertNotEqual(normalize('12 mm'), normalize('12 m'))

    def test_dedupe_key_ignores_word_order(self):
        self.assertEqual(dedupe_key('Цемент М400 50кг'), dedupe_key('50 kg sement M-400'))

    def test_uzbek_cyrillic(self):
        self.assertEqual(uz_to_cyrillic("O‘zbekiston g‘isht {n} ta eshik"), 'Ўзбекистон ғишт {n} та эшик')

    def test_attributes_from_name(self):
        p = Product.objects.create(category=self.category(), name='Цемент М400 50 кг', name_key='x')
        self.assertEqual((p.grade, p.weight_kg), ('M400', Decimal('50.000')))


class Api(Base):
    def setUp(self):
        super().setUp()
        s = self.seller()
        self.offer(s, name='Цемент М400 50кг', cat='cement')
        self.offer(s, name='Газоблок D500 600x300x200', cat='gasblock')
        self.offer(s, name='Кирпич красный', cat='brick')

    def names(self, q):
        return [r['name'] for r in self.api.get('/api/v1/products', {'q': q}).json()['results']]

    def test_latin_query_finds_cyrillic_product(self):
        self.assertEqual(self.names('sement m400'), ['Цемент М400 50кг'])
        self.assertEqual(self.names('gisht'), ['Кирпич красный'])
        self.assertEqual(self.names('brick'), ['Кирпич красный'])
        self.assertEqual(self.names('gazablok'), ['Газоблок D500 600x300x200'])

    def test_typos(self):
        self.assertEqual(self.names('semnt'), ['Цемент М400 50кг'])
        self.assertEqual(self.names('zzzzqqq'), [])


class UzbekCyrillic(Base):
    def test_category_names_and_user_language(self):
        c = self.category('brick')
        c.name_uz = 'G‘isht'
        c.save()
        self.offer(self.seller(), cat='brick', name='Brick')
        names = [x['name'] for x in self.api.get('/api/v1/categories', {'lang': 'oz'}).json()]
        self.assertIn('Ғишт', names)
        u = self.user()
        self.login(u)
        self.api.patch('/api/v1/me', {'language': 'oz'}, format='json')
        u.refresh_from_db()
        self.assertEqual(u.language, 'oz')
        from apps.notify.service import notify
        self.assertTrue(notify(u, 'client_paid', n=7).text.startswith('✅ Буюртма #7'))

    def test_links_are_not_transliterated(self):
        self.assertEqual(uz_to_cyrillic('saytda: https://bmg.uz/uz/account'), 'сайтда: https://bmg.uz/uz/account')
