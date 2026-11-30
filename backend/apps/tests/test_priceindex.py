from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.catalog.models import Product
from apps.core.models import Setting
from apps.priceindex import service
from apps.priceindex.models import IndexItem, PriceSnapshot, SnapshotRun

from django.test import override_settings

from .base import Base


class PriceIndexTests(Base):
    def setUp(self):
        super().setUp()
        IndexItem.objects.all().delete()
        self.item = IndexItem.objects.create(slug='cement-m400', name_uz='Sement', name_ru='Цемент', name_en='Cement',
                                             category_slug='cement', grade='M400', unit='bag')

    def cement(self, seller, price, name='Cement M400 50kg', grade='M400', unit='bag'):
        o = self.offer(seller, price=price, name=name)
        Product.objects.filter(pk=o.product_id).update(grade=grade, unit=unit)
        return o

    def test_math(self):
        v = [Decimal(x) for x in (10, 20, 30, 40)]
        self.assertEqual(service.quantile(v, '0.5'), Decimal('25'))
        self.assertEqual(service.trim([Decimal(x) for x in (100, 101, 102, 103, 1000)]),
                         [Decimal(x) for x in (100, 101, 102, 103)])
        self.assertEqual(len(service.trim([Decimal(1), Decimal(1000)])), 2)   # too few to judge outliers

    def test_snapshot_one_vote_per_seller_and_matching(self):
        a, b, c = self.seller(), self.seller(), self.seller()
        self.cement(a, 60000)
        self.cement(a, 50000, name='Cement M400 other brand')     # a's lowest counts, once
        self.cement(b, 62000)
        self.cement(c, 64000)
        self.cement(c, 1000, name='Cement M500', grade='M500')    # other grade: not this item
        self.cement(c, 900, name='Cement M400 tonne', unit='t')   # other unit: not this item
        self.assertEqual(service.snapshot(), 1)
        s = PriceSnapshot.objects.get(item=self.item, city='Tashkent')
        self.assertEqual((s.sellers, s.offers, s.median, s.low), (3, 4, Decimal('62000.00'), Decimal('50000.00')))

    def test_stale_or_unapproved_offers_are_ignored(self):
        self.cement(self.seller(status='pending'), 10)
        o = self.cement(self.seller(), 60000)
        Setting.objects.create(key='offer_stale_hide_days', value=7)
        type(o).objects.filter(pk=o.pk).update(confirmed_at=timezone.now() - timedelta(days=30))
        self.assertEqual(service.snapshot(), 0)

    def test_due_once_a_day_even_when_public_pages_are_off(self):
        self.cement(self.seller(), 60000)
        self.assertFalse(service.on())
        self.assertEqual(service.snapshot_if_due(), 1)
        self.assertIsNone(service.snapshot_if_due())
        self.assertTrue(SnapshotRun.objects.filter(date=timezone.localdate()).exists())

    def test_public_api_off_by_default(self):
        self.assertEqual(self.api.get('/api/v1/price-index').status_code, 404)
        self.assertEqual(self.api.get('/api/v1/price-index/cement-m400').status_code, 404)

    def test_city_hidden_below_min_sellers_and_change(self):
        self.enable('price_index')
        today = timezone.localdate()
        for days, price in ((30, 50000), (7, 55000), (0, 60500)):
            PriceSnapshot.objects.create(item=self.item, city='Tashkent', date=today - timedelta(days=days),
                                         median=price, p25=price, p75=price, low=price, high=price, sellers=3, offers=3)
        PriceSnapshot.objects.create(item=self.item, city='Samarkand', date=today, median=1, p25=1, p75=1, low=1,
                                     high=1, sellers=2, offers=2)
        r = self.api.get('/api/v1/price-index?lang=uz').json()
        self.assertEqual(r['cities'], ['Tashkent'])
        row = r['items'][0]
        self.assertEqual((row['now']['median'], row['change_7d'], row['change_30d']), ('60500.00', '10.0', '21.0'))
        r = self.api.get('/api/v1/price-index?city=Samarkand').json()
        self.assertEqual(r['items'], [])        # 2 sellers: not published, no single price leaks
        d = self.api.get('/api/v1/price-index/cement-m400?city=Tashkent').json()
        self.assertGreaterEqual(len(d['series']), 2)
        self.assertEqual([c['city'] for c in d['cities']], ['Tashkent'])

    @override_settings(ADMIN_ALLOWED_IPS=['10.0.0.1'])
    def test_seller_position_and_admin_post(self):
        self.enable('price_index')
        a, b, c = self.seller(), self.seller(), self.seller()
        for s_, p in ((a, 60000), (b, 62000), (c, 66000)):
            self.cement(s_, p)
        service.snapshot()
        self.login(c.user)
        rows = self.api.get('/api/v1/seller/price-position').json()
        self.assertEqual((rows[0]['median'], rows[0]['diff_percent']), ('62000.00', '6.5'))
        self.admin_login()
        r = self.api.get('/admin-api/price-index/post?city=Tashkent', REMOTE_ADDR='10.0.0.1')
        self.assertEqual(r.status_code, 200)
        self.assertIn('62 000', r.json()['text']['uz'])
        items = self.api.get('/admin-api/price-index/items', REMOTE_ADDR='10.0.0.1').json()
        self.assertEqual(items['items'][0]['products'], 1)   # one product, three sellers
        r = self.api.post('/admin-api/price-index/items', {'slug': 'bad slug!', 'name_ru': 'x', 'category_slug': 'x'},
                          format='json', REMOTE_ADDR='10.0.0.1')
        self.assertEqual(r.status_code, 400)
