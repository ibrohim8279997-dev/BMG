"""Installments: off by default; an approved, correctly signed operator callback pays the order like money did."""
import hashlib
import hmac
import json
from decimal import Decimal

from django.test import override_settings
from rest_framework.test import APIClient

from apps.core.models import Setting
from apps.orders.models import CartItem, Order

from .base import Base

SECRET = 'inst-secret'


@override_settings(INSTALLMENT_TEST_SECRET=SECRET)
class Installments(Base):
    def setUp(self):
        super().setUp()
        self.c = self.user()
        CartItem.objects.create(user=self.c, offer=self.offer(self.seller()), qty=5)
        self.login(self.c)
        self.oid = self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full', 'address': 'Olmazor 3'},
                                 format='json').json()['id']

    def on(self):
        Setting.objects.create(key='feature_installments', value=True)
        Setting.objects.create(key='installment_provider', value='test')

    def callback(self, app_id, approved, secret=SECRET):
        body = json.dumps({'application': app_id, 'approved': approved}).encode()
        sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return APIClient().post('/api/v1/payments/installments/test/callback', body, content_type='application/json',
                                HTTP_X_SIGNATURE=sig)

    def test_off_by_default(self):
        r = self.api.post(f'/api/v1/orders/{self.oid}/installment', {'months': 6}, format='json')
        self.assertEqual(r.json()['error'], 'installments_off')

    def test_approved_callback_pays_order_once(self):
        self.on()
        self.assertEqual(self.api.post(f'/api/v1/orders/{self.oid}/installment', {'months': 24}, format='json').status_code, 400)
        r = self.api.post(f'/api/v1/orders/{self.oid}/installment', {'months': 6}, format='json')
        self.assertIn('installment=test', r.json()['redirect_url'])
        app_id = Order.objects.get(pk=self.oid).installment.id
        self.assertEqual(self.callback(app_id, True, secret='forged').status_code, 400)
        self.assertEqual(Order.objects.get(pk=self.oid).status, 'pending_payment')
        self.assertEqual(self.callback(app_id, True).json()['status'], 'approved')
        o = Order.objects.get(pk=self.oid)
        self.assertEqual((o.status, o.amount_paid), ('paid', o.amount_due_online))
        self.assertEqual(self.callback(app_id, False).json()['status'], 'approved')     # repeat: no change

    def test_declined_leaves_order_unpaid(self):
        self.on()
        self.api.post(f'/api/v1/orders/{self.oid}/installment', {'months': 3}, format='json')
        self.callback(Order.objects.get(pk=self.oid).installment.id, False)
        self.assertEqual(Order.objects.get(pk=self.oid).status, 'pending_payment')
        self.assertEqual(Order.objects.get(pk=self.oid).amount_paid, Decimal('0'))
