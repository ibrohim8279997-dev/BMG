"""Small parcels: the BMG courier delivers a seller's part up to bmg_courier_max_kg; its fee is BMG's money."""
from decimal import Decimal

from django.test import override_settings

from apps.accounting.models import Deal
from apps.core.models import Setting
from apps.notify.models import Notification
from apps.orders.models import CartItem, Order
from apps.payments.models import Wallet

from .base import Base


class Courier(Base):
    def setUp(self):
        super().setUp()
        self.legacy_fee()
        Setting.objects.create(key='ops_telegram_chat_id', value='-100123')
        self.c = self.user()
        self.s = self.seller(delivery=50000)
        self.light = self.offer(self.s, price=20000, stock=100, name='Шпаклёвка 5 кг', cat='plaster')
        self.heavy = self.offer(self.s, price=60000, stock=100, name='Цемент М400 50 кг')
        Wallet.objects.create(user=self.c, balance=Decimal('10000000'))
        self.login(self.c)

    def order(self, offer, qty, mode='full', city='Tashkent'):
        CartItem.objects.update_or_create(user=self.c, offer=offer, defaults={'qty': qty})
        r = self.api.post('/api/v1/orders', {'city': city, 'payment_mode': mode, 'address': 'Sergeli 5-12'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def test_light_part_goes_by_courier_and_fee_is_bmgs(self):
        o = self.order(self.light, 2)                                   # 10 kg
        self.assertEqual((o['delivery_total'], o['bmg_delivery_total']), ('30000.00', '30000.00'))
        self.assertEqual(o['parts'][0]['delivery_by'], 'bmg')
        self.api.post(f"/api/v1/orders/{o['id']}/pay", format='json')
        deal = Deal.objects.get(order_id=o['id'])
        self.assertEqual((deal.delivery, deal.held), (0, 40000))      # seller gets goods money only
        self.assertTrue(Notification.objects.filter(kind='ops_courier_task', chat_id=-100123).exists())
        self.assertIn('BMG', Notification.objects.get(kind='seller_new_order').text)

    def test_heavy_or_unknown_weight_goes_by_seller(self):
        o = self.order(self.heavy, 1)                                   # 50 kg > 30
        self.assertEqual((o['delivery_total'], o['bmg_delivery_total'], o['parts'][0]['delivery_by']),
                         ('50000.00', '0.00', 'seller'))

    def test_other_city_goes_by_seller(self):
        from apps.sellers.models import DeliveryRule
        DeliveryRule.objects.create(seller=self.s, region='Samarkand', cost=Decimal('70000'))
        o = self.order(self.light, 2, city='Samarkand')
        self.assertEqual(o['bmg_delivery_total'], '0.00')

    def test_cash_mode_courier_is_paid_online(self):
        o = self.order(self.light, 2, mode='cash')
        self.assertEqual(Decimal(o['amount_due_online']), Decimal(o['prepayment']) + Decimal('30000'))

    def test_reject_returns_courier_fee_too(self):
        o = self.order(self.light, 2)
        self.api.post(f"/api/v1/orders/{o['id']}/pay", format='json')
        self.login(self.s.user)
        self.api.post(f"/api/v1/sellers/me/orders/{o['id']}/reject", {'reason': 'other'}, format='json')
        order = Order.objects.get(pk=o['id'])
        self.assertEqual(sum(r.amount for r in order.refunds.all()), Decimal('70000'))

    @override_settings(ADMIN_ALLOWED_IPS=['10.0.0.1'])
    def test_staff_marks_courier_delivery(self):
        import pyotp
        from rest_framework.test import APIClient
        from apps.accounts.models import StaffMembership, StaffRole, TotpDevice, User
        from .test_admin_calc_ai import PW
        o = self.order(self.light, 2)
        self.api.post(f"/api/v1/orders/{o['id']}/pay", format='json')
        self.login(self.s.user)
        self.api.post(f"/api/v1/sellers/me/orders/{o['id']}/ship", format='json')    # handed to the courier
        u = User.objects.create_user('ops1', password=PW, is_staff=True, role='staff')
        StaffMembership.objects.create(user=u, role=StaffRole.objects.create(name='ops', permissions=['orders']))
        secret = pyotp.random_base32()
        TotpDevice.objects.create(user=u, secret=secret)
        adm = APIClient()
        adm.post('/admin-api/login', {'username': 'ops1', 'password': PW, 'otp': pyotp.TOTP(secret).now()},
                 format='json', REMOTE_ADDR='10.0.0.1')
        url = f"/admin-api/orders/{o['id']}/courier-delivered"
        self.assertEqual(adm.post(url, {'seller_id': 999}, format='json', REMOTE_ADDR='10.0.0.1').status_code, 404)
        self.assertEqual(adm.post(url, {'seller_id': self.s.id}, format='json', REMOTE_ADDR='10.0.0.1').status_code, 200)
        self.assertEqual(Order.objects.get(pk=o['id']).status, 'completed')
