"""Seller acceptance flow, delivery address, partial refunds, deadlines and Telegram notifications."""
from datetime import datetime, timedelta
from decimal import Decimal
from unittest import mock

from django.utils import timezone

from apps.notify.models import Notification
from apps.orders import lifecycle
from apps.orders.models import CartItem, Order, Refund
from apps.payments.models import Wallet

from .base import Base

ADDR = {'address': 'Chilonzor 9-kvartal, 12-uy', 'landmark': 'Makro', 'floor': 3, 'unloading': True,
        'lat': '41.285', 'lng': '69.203', 'delivery_slot': 'morning', 'contact_phone': '+998901112233'}


def tash(y, mo, d, h, mi=0):
    return timezone.make_aware(datetime(y, mo, d, h, mi))


class Deadline(Base):
    def test_working_hours(self):
        self.assertEqual(lifecycle.accept_deadline(tash(2026, 12, 1, 10)), tash(2026, 12, 1, 12))
        self.assertEqual(lifecycle.accept_deadline(tash(2026, 12, 1, 18)), tash(2026, 12, 2, 10))   # 1h today + 1h
        self.assertEqual(lifecycle.accept_deadline(tash(2026, 12, 1, 23)), tash(2026, 12, 2, 11))   # night order
        self.assertEqual(lifecycle.accept_deadline(tash(2026, 12, 1, 6)), tash(2026, 12, 1, 11))


class Flow(Base):
    def setUp(self):
        super().setUp()
        self.legacy_fee()
        self.c = self.user()
        self.s1, self.s2 = self.seller(delivery=1000), self.seller(delivery=1000)
        self.o1 = self.offer(self.s1, price=10000, stock=50, name='Cement')
        self.o2 = self.offer(self.s2, price=5000, stock=50, name='Brick', cat='brick')
        self.login(self.c)

    def place(self, offers=None, **extra):
        for o in offers or (self.o1, self.o2):
            CartItem.objects.update_or_create(user=self.c, offer=o, defaults={'qty': 10})
        Wallet.objects.update_or_create(user=self.c, defaults={'balance': Decimal('1000000')})
        r = self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full', **ADDR, **extra}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        with self.captureOnCommitCallbacks(execute=False):
            self.api.post(f"/api/v1/orders/{r.json()['id']}/pay", format='json')
        return Order.objects.get(pk=r.json()['id'])

    def act(self, seller, oid, action, **body):
        self.login(seller.user)
        r = self.api.post(f'/api/v1/sellers/me/orders/{oid}/{action}', body, format='json')
        self.login(self.c)
        return r

    def test_address_is_stored_and_required(self):
        CartItem.objects.create(user=self.c, offer=self.o1, qty=1)
        r = self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full'}, format='json')
        self.assertEqual(r.json()['error'], 'address_required')
        for bad in ({'lat': '200', 'lng': '1'}, {'floor': 'x'}, {'delivery_slot': 'night'},
                    {'delivery_date': '2000-01-01'}, {'contact_phone': '<script>'}):
            r = self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full', **ADDR, **bad}, format='json')
            self.assertEqual(r.status_code, 400, bad)
        o = self.place()
        self.assertEqual((o.address, o.floor, o.unloading, str(o.lat)), (ADDR['address'], 3, True, '41.285000'))

    def test_paid_order_notifies_sellers_with_buttons_and_starts_clock(self):
        o = self.place()
        kinds = sorted(Notification.objects.values_list('kind', flat=True))
        self.assertEqual(kinds, ['client_paid', 'seller_new_order', 'seller_new_order'])
        n = Notification.objects.filter(user=self.s1.user).first()
        self.assertIn('Chilonzor', n.text)
        self.assertIn('yandex.uz/maps', n.text)
        self.assertEqual(n.buttons[0][0]['callback_data'], f'so:acc:{o.id}')
        self.assertTrue(all(i.accept_by for i in o.items.all()))

    def test_accept_ship_deliver(self):
        o = self.place()
        self.assertEqual(self.act(self.s1, o.id, 'deliver').status_code, 404)
        self.assertEqual(self.act(self.s1, o.id, 'accept').status_code, 200)
        self.assertEqual(self.act(self.s1, o.id, 'accept').json()['error'], 'invalid_state')
        self.assertEqual(self.act(self.s1, o.id, 'ship').status_code, 200)
        self.login(self.s1.user)
        self.assertEqual(self.api.post(f'/api/v1/sellers/me/orders/{o.id}/fulfill').status_code, 200)
        self.login(self.c)
        d = self.api.get(f'/api/v1/orders/{o.id}').json()
        stages = {p['seller_id']: p['stage'] for p in d['parts']}
        self.assertEqual(stages, {self.s1.id: 'delivered', self.s2.id: 'new'})
        self.assertEqual(d['stage'], 'partly_delivered')

    def test_seller_cannot_touch_another_sellers_order(self):
        o = self.place(offers=[self.o1])
        self.assertEqual(self.act(self.s2, o.id, 'accept').status_code, 404)

    def test_reject_refunds_only_that_part_and_zeroes_stock(self):
        o = self.place()
        bal = Wallet.objects.get(user=self.c).balance
        self.assertEqual(self.act(self.s2, o.id, 'reject', reason='out_of_stock').status_code, 200)
        self.assertEqual(Wallet.objects.get(user=self.c).balance - bal, Decimal('51000'))   # 10 x 5000 + 1000 delivery
        self.o2.refresh_from_db()
        self.assertEqual(self.o2.stock, 0)
        o.refresh_from_db()
        self.assertEqual(o.status, 'paid')
        self.assertTrue(Notification.objects.filter(user=self.c, kind='client_rejected').exists())
        # the remaining seller delivers: the order completes without the rejected part
        self.act(self.s1, o.id, 'deliver')
        self.login(self.s1.user)
        self.api.post(f'/api/v1/sellers/me/orders/{o.id}/fulfill')
        o.refresh_from_db()
        self.assertEqual(o.status, 'completed')

    def test_all_rejected_cancels_and_refunds_everything(self):
        o = self.place()
        self.act(self.s1, o.id, 'reject', reason='cannot_deliver')
        self.act(self.s2, o.id, 'reject', reason='other')
        o.refresh_from_db()
        self.assertEqual((o.status, o.cancel_reason), ('cancelled', 'seller_rejected'))
        self.assertEqual(sum(r.amount for r in o.refunds.all()), o.amount_paid)
        self.o1.refresh_from_db()
        self.assertEqual(self.o1.stock, 50)                    # not an out-of-stock reason: stock returns

    def test_bad_reason_rejected(self):
        o = self.place()
        self.assertEqual(self.act(self.s1, o.id, 'reject', reason='bored').json()['error'], 'invalid_request')

    def test_timeout_rejects_unanswered_sellers_only(self):
        o = self.place()
        self.act(self.s1, o.id, 'accept')
        later = timezone.now() + timedelta(days=3)
        self.assertEqual(lifecycle.expire_unaccepted(later), 1)
        items = {i.seller_id: i for i in o.items.all()}
        self.assertEqual((items[self.s1.id].seller_status, items[self.s2.id].seller_status), ('accepted', 'rejected'))
        self.assertEqual(items[self.s2.id].reject_reason, 'timeout')
        self.assertTrue(Notification.objects.filter(user=self.s2.user, kind='seller_timeout').exists())
        self.assertEqual(lifecycle.expire_unaccepted(later), 0)

    def test_staff_refund_after_partial_does_not_pay_twice(self):
        from apps.orders import services as svc
        o = self.place()
        self.act(self.s2, o.id, 'reject', reason='other')
        staff = self.user('staff')
        svc.refund_order(o.id, 'bmg', staff)
        o.refresh_from_db()
        self.assertEqual(sum(r.amount for r in o.refunds.all()), o.amount_paid)
        self.assertEqual(Refund.objects.filter(order=o, seller__isnull=True).count(), 1)


class Delivery(Base):
    def test_message_sent_to_linked_chat_and_skipped_without(self):
        from apps.accounts.models import TelegramLink
        from apps.notify.service import deliver, notify
        u, v = self.user(), self.user()
        TelegramLink.objects.create(phone=u.phone, telegram_id=77, chat_id=77)
        with mock.patch('apps.accounts.telegram.send_message', return_value={'ok': True}) as send:
            a = deliver(notify(u, 'client_paid', n=5).pk)
            b = deliver(notify(v, 'client_paid', n=6).pk)
        self.assertEqual((a.status, b.status), ('sent', 'skipped'))
        self.assertEqual(send.call_args[0][0], 77)

    def test_failure_retries_then_gives_up(self):
        from apps.notify.service import deliver, notify
        u = self.user()
        u.telegram_id = 99
        u.save()
        n = notify(u, 'client_paid', n=1)
        with mock.patch('apps.accounts.telegram.send_message', return_value=None):
            for _ in range(5):
                deliver(n.pk)
        n.refresh_from_db()
        self.assertEqual((n.status, n.attempts), ('failed', 5))


class Frozen(Base):
    """Frozen features stay off until a superadmin switches them on."""
    def test_public_config_lists_switches_off(self):
        f = self.api.get('/api/v1/config').json()['features']
        self.assertEqual(f, {'finance_model': False, 'crm': False, '3d_interior': False, 'complex_object': False,
                             'installments': False, 'masters': False, 'web_push': False, 'price_index': False,
                             'prorab': False})

    def test_complex_object_refused_when_frozen(self):
        self.login(self.user())
        r = self.api.post('/api/v1/objects', {'type': 'complex', 'area': 5000, 'floors': 9, 'city': 'Tashkent'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_crm_outbox_waits_when_frozen(self):
        from django.test import override_settings
        from apps.crm import sender
        with override_settings(CRM_BASE_URL='https://crm.example', CRM_API_KEY='k', CRM_WEBHOOK_SECRET='s'):
            self.assertEqual(sender.process_due(), 0)


class FunnelEvents(Base):
    def test_client_steps_validated_and_hashed_server_steps_recorded(self):
        from apps.core.events import funnel
        from apps.core.models import Event
        sid = 'a' * 32
        self.assertEqual(self.api.post('/api/v1/events', {'name': 'calc_started', 'sid': sid}, format='json').status_code, 204)
        self.api.post('/api/v1/events', {'name': 'calc_started', 'sid': sid}, format='json')
        for bad in ({'name': 'order_paid', 'sid': sid}, {'name': 'calc_done', 'sid': 'x'}, {'name': 'hack', 'sid': sid}):
            self.assertEqual(self.api.post('/api/v1/events', bad, format='json').status_code, 400)
        e = Event.objects.get(name='calc_started', pk=Event.objects.first().pk)
        self.assertNotEqual(e.actor, sid)                     # stored hashed
        c, s = self.user(), self.seller()
        o = self.offer(s)
        from apps.orders.models import CartItem
        CartItem.objects.create(user=c, offer=o, qty=1)
        self.login(c)
        self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full', 'address': 'Chilonzor 1'}, format='json')
        f = {x['step']: x for x in funnel(30)['steps']}
        self.assertEqual((f['calc_started']['actors'], f['order_created']['actors']), (1, 1))
        self.assertEqual(f['order_paid']['actors'], 0)        # placed, not paid yet
        self.assertEqual(f['order_created']['from_start'], 100.0)
