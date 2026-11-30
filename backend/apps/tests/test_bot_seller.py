"""Seller works from Telegram: answers an order with the buttons, confirms stale prices, lists and updates prices."""
from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.utils import timezone

from apps.catalog.models import Offer, live_offers
from apps.notify import actions
from apps.notify.models import Notification
from apps.orders.models import CartItem, Order
from apps.payments.models import Wallet

from .base import Base
from .test_bot import SECRET, FakeSession, bmg_bot, btn, msg


@override_settings(BOT_API_SECRET=SECRET, SITE_URL='https://bmg.test')
class SellerInTelegram(Base):
    def setUp(self):
        super().setUp()
        self.s = self.seller()
        self.s.user.telegram_id = 4440001
        self.s.user.save()
        self.offer_ = self.offer(self.s, price=10000, stock=50)
        self.http = FakeSession()
        self.bot = bmg_bot.Bot('TKN', 'http://backend', SECRET, 'https://bmg.test', session=self.http)

    def texts(self):
        return [p['text'] for m, p in self.http.sent if m == 'sendMessage']

    def paid_order(self):
        c = self.user()
        CartItem.objects.create(user=c, offer=self.offer_, qty=2)
        Wallet.objects.create(user=c, balance=Decimal('100000'))
        self.login(c)
        oid = self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full', 'address': 'Yunusobod 4-12'},
                            format='json').json()['id']
        self.api.post(f'/api/v1/orders/{oid}/pay', format='json')
        return oid

    def test_accept_then_deliver_from_buttons(self):
        oid = self.paid_order()
        self.bot.handle(btn(4440001, f'so:acc:{oid}'))
        edit = [p for m, p in self.http.sent if m == 'editMessageReplyMarkup'][-1]
        self.assertEqual(edit['reply_markup']['inline_keyboard'][0][0]['callback_data'], f'so:shp:{oid}')
        self.bot.handle(btn(4440001, f'so:dlv:{oid}'))
        self.assertEqual(Order.objects.get(pk=oid).status, 'completed')
        self.bot.handle(btn(4440001, f'so:acc:{oid}'))                 # old button
        self.assertEqual(self.texts()[-1], actions.r('state', 'ru'))

    def test_stranger_cannot_press_seller_buttons(self):
        oid = self.paid_order()
        self.bot.handle(btn(999, f'so:acc:{oid}'))
        self.assertEqual(Order.objects.get(pk=oid).items.get().seller_status, 'new')

    def test_other_seller_cannot_answer(self):
        oid = self.paid_order()
        other = self.seller()
        other.user.telegram_id = 4440002
        other.user.save()
        self.bot.handle(btn(4440002, f'so:rjs:{oid}'))
        self.assertEqual(Order.objects.get(pk=oid).items.get().seller_status, 'new')

    def test_prices_list_and_update(self):
        mine = self.offer_.id
        theirs = self.offer(self.seller(), name='Other').id
        self.bot.handle(msg(4440001, '/narxlar'))
        self.assertIn(f'{mine} · Cement', self.texts()[-1])
        self.bot.handle(msg(4440001, f'{mine} 12 500 30\n{theirs} 1\n999999 5'))
        self.offer_.refresh_from_db()
        self.assertEqual((self.offer_.price, self.offer_.stock), (Decimal('12500'), Decimal('30')))
        self.assertEqual(Offer.objects.get(pk=theirs).price, Decimal('1000'))
        self.assertIn('2', self.texts()[-1])                           # two bad lines reported

    def test_stale_offers_hidden_reminded_and_confirmed(self):
        Offer.objects.filter(pk=self.offer_.pk).update(confirmed_at=timezone.now() - timedelta(days=8))
        self.assertFalse(live_offers().filter(pk=self.offer_.pk).exists())
        self.assertEqual(actions.remind_stale(), 1)
        self.assertEqual(actions.remind_stale(), 0)                     # not twice in two days
        n = Notification.objects.get(kind='seller_stale_offers')
        self.assertEqual(n.buttons[0][0]['callback_data'], 'of:ok')
        self.bot.handle(btn(4440001, 'of:ok'))
        self.assertTrue(live_offers().filter(pk=self.offer_.pk).exists())

    def test_stale_offer_cannot_be_ordered(self):
        c = self.user()
        CartItem.objects.create(user=c, offer=self.offer_, qty=1)
        Offer.objects.filter(pk=self.offer_.pk).update(confirmed_at=timezone.now() - timedelta(days=8))
        self.login(c)
        r = self.api.post('/api/v1/orders', {'city': 'Tashkent', 'payment_mode': 'full', 'address': 'Yunusobod 4-12'},
                          format='json')
        self.assertEqual(r.json()['error'], 'offer_unavailable')
