"""Builder's estimate link: markup inside prices, sellers hidden, public read-only, revocable."""
from decimal import Decimal

from rest_framework.test import APIClient

from apps.calculator.models import EstimateShare

from .base import Base

OBJ = {'type': 'apartment', 'area': 60, 'floors': 1, 'rooms': 2, 'city': 'Tashkent', 'zones': ['walls', 'floor']}


class Share(Base):
    def setUp(self):
        super().setUp()
        s = self.seller()
        for cat in ('plaster', 'paint', 'tile', 'cement', 'drywall'):
            self.offer(s, price=10000, stock=100000, cat=cat, name=f'{cat} item')
        self.prorab = self.user()
        self.login(self.prorab)

    def test_markup_hidden_and_sellers_removed(self):
        plain = self.api.post('/api/v1/calculate/preview', OBJ, format='json').json()
        r = self.api.post('/api/v1/estimates/share', {**OBJ, 'markup_percent': 15, 'title': 'Aka uyi'}, format='json')
        self.assertEqual(r.status_code, 201)
        guest = APIClient()
        shared = guest.get(f"/api/v1/estimates/{r.json()['token']}").json()
        self.assertEqual(shared['title'], 'Aka uyi')
        self.assertNotIn('markup', str(shared).lower())
        for a, b in zip(plain['lines'], shared['lines']):
            if a['best']:
                self.assertEqual(Decimal(b['best']['unit_price']), Decimal(a['best']['unit_price']) * Decimal('1.15'))
                self.assertEqual(b['best']['seller'], '')
                self.assertNotIn('offer_id', b['best'])
                self.assertEqual(b['alternatives'], [])
        self.assertGreater(Decimal(shared['total']), Decimal(plain['total']))
        pdf = guest.get(f"/api/v1/estimates/{r.json()['token']}", {'file': 'pdf', 'lang': 'uz'})
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertEqual(EstimateShare.objects.get().views, 2)

    def test_validation_and_revoke(self):
        for bad in ({**OBJ, 'markup_percent': 500}, {**OBJ, 'zones': ['kitchen']}, {**OBJ, 'type': 'castle'}):
            self.assertEqual(self.api.post('/api/v1/estimates/share', bad, format='json').status_code, 400)
        r = self.api.post('/api/v1/estimates/share', OBJ, format='json').json()
        other = self.user()
        self.login(other)
        self.assertEqual(self.api.delete(f"/api/v1/estimates/share/{r['id']}").status_code, 404)
        self.login(self.prorab)
        self.assertEqual(self.api.delete(f"/api/v1/estimates/share/{r['id']}").status_code, 204)
        self.assertEqual(APIClient().get(f"/api/v1/estimates/{r['token']}").status_code, 404)
        self.assertEqual(APIClient().get('/api/v1/estimates/nope').status_code, 404)
