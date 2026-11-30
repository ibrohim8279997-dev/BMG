"""Prorab programme (decisions 1A, 2A, 3A): order from a builder's link at real prices, bonus out of BMG's earnings,
credited after the hold, self-referral and cancelled orders earn nothing, payouts from a balance."""
from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.utils import timezone

from apps.core.models import Setting
from apps.notify.models import Notification
from apps.orders import lifecycle
from apps.orders.models import CartItem, Order
from apps.payments.models import Wallet
from apps.prorab import service
from apps.prorab.models import Bonus, ProrabProfile, Referral

from .base import Base
from .test_lifecycle import ADDR

OBJ = {'type': 'apartment', 'area': 60, 'floors': 1, 'rooms': 2, 'city': 'Tashkent', 'zones': ['walls', 'floor']}
CARD = '4111111111111111'


class Prorab(Base):
    def setUp(self):
        super().setUp()
        self.s = self.seller()
        for cat in ('plaster', 'paint', 'tile', 'cement', 'drywall'):
            self.offer(self.s, price=10000, stock=100000, cat=cat, name=f'{cat} item')
        self.pu = self.user()
        self.client_user = self.user()

    def make_prorab(self, approve=True):
        self.enable('prorab')
        self.login(self.pu)
        r = self.api.post('/api/v1/prorab/me', {'name': 'Akmal usta', 'city': 'Tashkent', 'card_number': CARD,
                                                'card_holder': 'AKMAL K'}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        p = ProrabProfile.objects.get(user=self.pu)
        if approve:
            p = service.approve(p)
        token = self.api.post('/api/v1/estimates/share', {**OBJ, 'markup_percent': 10}, format='json').json()['token']
        return p, token

    def order_from_link(self, user, token):
        self.login(user)
        r = self.api.post(f'/api/v1/estimates/{token}/order', format='json')
        self.assertEqual(r.status_code, 201, r.content)
        Wallet.objects.update_or_create(user=user, defaults={'balance': Decimal('100000000')})
        r = self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full', **ADDR}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        self.api.post(f"/api/v1/orders/{r.json()['id']}/pay", format='json')
        return Order.objects.get(pk=r.json()['id'])

    def test_everything_off_by_default(self):
        self.login(self.pu)
        for url in ('/api/v1/prorab/me', '/api/v1/prorab/orders', '/api/v1/prorab/ledger'):
            self.assertEqual(self.api.get(url).status_code, 404)
        self.assertEqual(self.api.post('/api/v1/estimates/x/order').status_code, 404)

    def test_link_order_bonus_hold_credit_and_payout(self):
        p, token = self.make_prorab()
        self.assertTrue(p.launch_partner)                      # first 10 partners: launch rate
        self.assertEqual(service.rate(p), Decimal('2'))
        o = self.order_from_link(self.client_user, token)
        # 2A: the client pays the sellers' real prices, not the marked-up estimate
        self.assertTrue(all(i.unit_price == Decimal('10000') for i in o.items.all()))
        b = Bonus.objects.get(order=o)
        self.assertEqual((b.prorab_id, b.percent, b.status), (p.id, Decimal('2.00'), 'pending'))
        self.assertTrue(Notification.objects.filter(user=self.pu, kind='prorab_order').exists())
        lifecycle.deliver(o.id, self.s)
        o.refresh_from_db()
        self.assertEqual(o.status, 'completed')
        service.settle_due()
        b.refresh_from_db()
        self.assertEqual(b.status, 'pending')                  # 3A: not before the 14-day hold
        service.settle_due(timezone.now() + timedelta(days=15))
        b.refresh_from_db()
        expected = min((o.goods_total * 2 / 100).quantize(Decimal('0.01')), o.commission_total + o.prepayment)
        self.assertEqual((b.status, b.amount), ('credited', expected))
        self.assertEqual(service.balance(p), expected)
        self.assertTrue(Notification.objects.filter(user=self.pu, kind='prorab_bonus').exists())
        # payout: min, one at a time, rejected money comes back
        Setting.objects.create(key='prorab_payout_min', value=0)
        self.login(self.pu)
        self.assertEqual(self.api.post('/api/v1/prorab/payout', {'amount': str(expected + 1)}, format='json')
                         .json()['error'], 'invalid_amount')
        r = self.api.post('/api/v1/prorab/payout', {'amount': str(expected)}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.api.post('/api/v1/prorab/payout', {'amount': '1'}, format='json').json()['error'],
                         'payout_pending')
        self.assertEqual(service.balance(p), 0)
        service.decide_payout(r.json()['id'], False, None)
        self.assertEqual(service.balance(p), expected)
        me = self.api.get('/api/v1/prorab/me').json()
        self.assertEqual((me['balance'], me['orders'], me['shares'][0]['orders'], me['profile']['card']),
                         (str(expected), 1, 1, '**** 1111'))
        rows = self.api.get('/api/v1/prorab/orders').json()
        self.assertNotIn(self.client_user.phone, str(rows))   # the builder never sees the client's contacts

    def test_self_referral_and_unapproved_builder_earn_nothing(self):
        p, token = self.make_prorab(approve=False)
        self.order_from_link(self.client_user, token)          # builder not approved yet
        self.assertFalse(Bonus.objects.exists())
        service.approve(p)
        self.order_from_link(self.pu, token)                   # the builder through his own link
        self.assertFalse(Referral.objects.filter(client=self.pu).exists())
        self.assertFalse(Bonus.objects.exists())
        twin = self.user(phone=self.pu.phone.replace('+998', '+997'))
        twin.registration_ip = self.pu.registration_ip = '1.2.3.4'
        twin.save(); self.pu.save()
        self.order_from_link(twin, token)                      # same registration IP
        self.assertFalse(Bonus.objects.exists())

    def test_cancelled_order_voids_bonus(self):
        p, token = self.make_prorab()
        o = self.order_from_link(self.client_user, token)
        lifecycle.reject(o.id, self.s, 'cannot_deliver')
        service.settle_due(timezone.now() + timedelta(days=30))
        b = Bonus.objects.get(order=o)
        self.assertEqual((b.status, b.void_reason), ('void', 'order_cancelled'))

    def test_prorab_tariff_fee(self):
        p, _ = self.make_prorab()
        self.assertEqual(service.fee_percent(self.pu, Decimal('2')), Decimal('2'))
        for _ in range(3):
            Order.objects.create(client=self.pu, city='Tashkent', payment_mode='full', goods_total=1, delivery_total=0,
                                 total=1, prepayment=0, amount_due_online=1, status='completed',
                                 completed_at=timezone.now())
        from apps.accounts.models import User
        self.assertEqual(service.fee_percent(User.objects.get(pk=self.pu.pk), Decimal('2')), Decimal('1'))
        self.assertEqual(service.fee_percent(self.client_user, Decimal('2')), Decimal('2'))

    def test_card_is_validated(self):
        self.enable('prorab')
        self.login(self.pu)
        r = self.api.post('/api/v1/prorab/me', {'name': 'Akmal', 'city': 'Tashkent', 'card_number': '4111111111111112',
                                                'card_holder': 'AKMAL K'}, format='json')
        self.assertEqual(r.json()['error'], 'invalid_card')

    @override_settings(ADMIN_ALLOWED_IPS=['10.0.0.1'])
    def test_admin_approve_and_share_report(self):
        p, token = self.make_prorab(approve=False)
        self.admin_login()
        r = self.api.put(f'/admin-api/prorabs/{p.id}', {'status': 'approved'}, format='json', REMOTE_ADDR='10.0.0.1')
        self.assertEqual((r.status_code, r.json()['rate_percent']), (200, '2'))
        self.order_from_link(self.client_user, token)
        self.admin_login('admin2')
        rep = self.api.get('/admin-api/prorabs', REMOTE_ADDR='10.0.0.1').json()
        self.assertEqual(rep['share_30d']['via_prorab'], 1)
        o2 = self.order_from_link(self.user(), token)
        self.admin_login('admin3')
        r = self.api.put(f'/admin-api/prorabs/{p.id}', {'status': 'blocked'}, format='json', REMOTE_ADDR='10.0.0.1')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Bonus.objects.get(order=o2).void_reason, 'blocked')   # pending bonuses of a blocked builder
