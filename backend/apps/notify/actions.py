"""What a seller can do from Telegram without opening the site: answer an order (buttons under the order message),
confirm that prices are unchanged, list own prices and update them by replying "ID price [stock]" lines."""
import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from apps.catalog.models import Offer
from apps.core.models import Setting

from .models import Notification
from .service import notify
from .texts import lang_of

R = {
    'done': {'uz': '✅ Bajarildi', 'ru': '✅ Готово', 'en': '✅ Done'},
    'state': {'uz': 'Bu buyurtma holati allaqachon o‘zgargan.', 'ru': 'Статус этого заказа уже изменился.',
              'en': 'This order has already changed.'},
    'not_seller': {'uz': 'Bu amal faqat tasdiqlangan sotuvchilar uchun.', 'ru': 'Только для подтверждённых продавцов.',
                   'en': 'For approved sellers only.'},
    'offers_ok': {'uz': '👌 {n} ta narx tasdiqlandi.', 'ru': '👌 Подтверждено цен: {n}.', 'en': '👌 {n} prices confirmed.'},
    'list_head': {'uz': 'Narxlaringiz (ID · nomi · narx · qoldiq). O‘zgartirish uchun yozing: ID narx qoldiq\n'
                        'Masalan: 123 52000 400',
                  'ru': 'Ваши цены (ID · название · цена · остаток). Чтобы изменить, напишите: ID цена остаток\n'
                        'Например: 123 52000 400',
                  'en': 'Your prices (ID · name · price · stock). To change, send: ID price stock\nExample: 123 52000 400'},
    'updated': {'uz': '✅ Yangilandi: {ok}. Xato qatorlar: {bad}', 'ru': '✅ Обновлено: {ok}. Строк с ошибкой: {bad}',
                'en': '✅ Updated: {ok}. Lines with errors: {bad}'},
    'empty': {'uz': 'Sizda hali narxlar yo‘q.', 'ru': 'У вас пока нет цен.', 'en': 'You have no prices yet.'},
}
ACTIONS = {'acc': 'accept', 'shp': 'ship', 'dlv': 'deliver', 'rjs': 'out_of_stock', 'rjd': 'cannot_deliver'}
LINE = re.compile(r'^\s*(\d{1,10})\s+([\d\s.,]{1,20}?)(?:\s+(\d[\d.,]{0,14}))?\s*$')


def r(key, lang, **kw):
    return R[key].get(lang, R[key]['ru']).format(**kw)


def approved_seller(user):
    s = getattr(user, 'seller', None) if user else None
    return s if s is not None and s.is_approved else None


def confirm_offers(seller):
    return Offer.objects.filter(seller=seller, active=True).update(confirmed_at=timezone.now())


def handle_button(user, data):
    """Returns (reply text, inline keyboard rows for the edited message or None)."""
    from apps.orders import lifecycle
    from apps.orders.models import Order
    from apps.orders.services import OrderError
    lang = lang_of(user)
    seller = approved_seller(user)
    if seller is None:
        return r('not_seller', lang), None
    if data == 'of:ok':
        return r('offers_ok', lang, n=confirm_offers(seller)), None
    m = re.fullmatch(r'so:(acc|shp|dlv|rjs|rjd):(\d{1,10})', data or '')
    if not m:
        return r('state', lang), None
    action, oid = ACTIONS[m.group(1)], int(m.group(2))
    try:
        if action in ('accept', 'ship', 'deliver'):
            getattr(lifecycle, action)(oid, seller)
        else:
            lifecycle.reject(oid, seller, action)
    except (OrderError, Order.DoesNotExist):     # an old button: the order moved on or is not this seller's
        return r('state', lang), None
    nxt = {'accept': 'accepted', 'ship': 'shipping'}.get(action)
    from .service import button
    rows = [[button(k, d, lang) for k, d in row] for row in lifecycle.seller_buttons(oid, nxt)] if nxt else None
    return r('done', lang), rows


def price_list(user):
    lang = lang_of(user)
    seller = approved_seller(user)
    if seller is None:
        return r('not_seller', lang)
    rows = seller.offers.select_related('product').order_by('product__name')[:60]
    if not rows:
        return r('empty', lang)
    lines = [f'{o.id} · {o.product.name[:40]} · {o.price.normalize():f} · {o.stock.normalize():f}' for o in rows]
    return r('list_head', lang) + '\n\n' + '\n'.join(lines)


def _num(v):
    d = Decimal(re.sub(r'[\s]', '', v).replace(',', '.'))
    if not d.is_finite() or d < 0:
        raise InvalidOperation
    return d


def price_update(user, text):
    """Each line: "<offer id> <price> [stock]". Only the seller's own offers; invalid lines are counted, not applied."""
    lang = lang_of(user)
    seller = approved_seller(user)
    if seller is None:
        return r('not_seller', lang)
    ok = bad = 0
    for line in (text or '').splitlines()[:100]:
        if not line.strip():
            continue
        m = LINE.match(line)
        o = Offer.objects.filter(pk=int(m.group(1)), seller=seller).first() if m else None
        try:
            price = _num(m.group(2)) if o else None
            stock = _num(m.group(3)) if o and m.group(3) else None
        except InvalidOperation:
            price = None
        if o is None or price is None or price <= 0 or price >= Decimal('1e12') or (stock is not None and stock >= Decimal('1e9')):
            bad += 1
            continue
        o.price, o.confirmed_at, o.active = price, timezone.now(), True
        if stock is not None:
            o.stock = stock
        o.save()
        ok += 1
    return r('updated', lang, ok=ok, bad=bad)


def remind_stale(now=None):
    """Ask each seller with offers older than the reminder age to confirm them (at most once in two days)."""
    now = now or timezone.now()
    remind, hide = int(Setting.get('offer_stale_remind_days') or 0), int(Setting.get('offer_stale_hide_days') or 0)
    if remind <= 0:
        return 0
    from apps.sellers.models import Seller
    sent = 0
    stale = Offer.objects.filter(active=True, confirmed_at__lt=now - timedelta(days=remind), seller__status='approved')
    for seller in Seller.objects.filter(pk__in=stale.values('seller_id')).select_related('user'):
        if Notification.objects.filter(user=seller.user, kind='seller_stale_offers',
                                       created_at__gte=now - timedelta(days=2)).exists():
            continue
        notify(seller.user, 'seller_stale_offers', [[('offers_ok', 'of:ok')]],
               count=stale.filter(seller=seller).count(), days=remind, hide=hide or '—')
        sent += 1
    return sent
