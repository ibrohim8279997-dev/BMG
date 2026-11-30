"""What happens to a paid order per seller: the seller accepts, ships and delivers it, or rejects it (or does not
answer within the working-hours deadline) and the client gets that seller's part of the money back right away.

Item states (OrderItem.seller_status): new -> accepted -> shipping -> delivered;  new/accepted -> rejected."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from apps.accounting import deals
from apps.catalog.models import Offer
from apps.core.models import Setting
from apps.crm import events as crm
from apps.notify.service import notify, notify_ops
from apps.notify.texts import OPS, REASONS, SLOTS, WORDS, lang_of, pick
from apps.payments import wallet

from .models import Order, OrderItem, Refund
from .services import OrderError, fulfill, q

REJECT_REASONS = ('out_of_stock', 'cannot_deliver', 'other')
OPEN = ('new', 'accepted')


# ---- deadline: N minutes of working time (Tashkent), so a night order is not cancelled before the market opens

def accept_deadline(start=None):
    minutes = int(Setting.get('seller_accept_minutes') or 0)
    if minutes <= 0:
        return None
    h0, h1 = int(Setting.get('work_hour_start')), int(Setting.get('work_hour_end'))
    t = timezone.localtime(start or timezone.now())
    left = timedelta(minutes=minutes)
    while True:
        day_open = timezone.make_aware(datetime.combine(t.date(), time(h0)), t.tzinfo)
        day_close = timezone.make_aware(datetime.combine(t.date(), time(h1)), t.tzinfo)
        if t < day_open:
            t = day_open
        if t >= day_close:
            t = day_open + timedelta(days=1)
            continue
        if t + left <= day_close:
            return t + left
        left -= day_close - t
        t = day_open + timedelta(days=1)


# ---- message helpers

def _money(v):
    return f'{int(Decimal(v)):,}'.replace(',', ' ') + ' UZS'


def _where(order, lang):
    parts = [order.city, order.address]
    if order.landmark:
        parts.append(f'({order.landmark})')
    if order.floor is not None:
        parts.append(f'{order.floor} {pick(WORDS, "floor", lang)}')
    if order.unloading:
        parts.append(pick(WORDS, 'unloading', lang))
    text = ', '.join(p for p in parts if p)
    if order.lat is not None and order.lng is not None:
        text += f'\n🗺 https://yandex.uz/maps/?pt={order.lng},{order.lat}&z=17&l=map'
    if order.contact_phone:
        text += f'\n📞 {order.contact_phone}'
    if order.comment:
        text += f'\n💬 {order.comment}'
    return text


def _when(order, lang):
    if not order.delivery_date:
        return pick(WORDS, 'asap', lang)
    slot = pick(SLOTS, order.delivery_slot, lang) if order.delivery_slot in SLOTS else ''
    return f'{order.delivery_date:%d.%m.%Y} {slot}'.strip()


def seller_buttons(order_id, stage):
    if stage == 'new':
        return [[('accept', f'so:acc:{order_id}')],
                [('reject_stock', f'so:rjs:{order_id}'), ('reject_delivery', f'so:rjd:{order_id}')]]
    if stage == 'accepted':
        return [[('ship', f'so:shp:{order_id}'), ('deliver', f'so:dlv:{order_id}')]]
    if stage == 'shipping':
        return [[('deliver', f'so:dlv:{order_id}')]]
    return []


def _seller_items(order, seller):
    return [i for i in order.items.all() if i.seller_id == seller.id]


# ---- transitions

def on_paid(order):
    """Called inside the transaction that made the order paid: start each seller's clock and tell everyone."""
    from apps.core.models import track
    track('order_paid', user=order.client, total=str(order.total))
    deadline = accept_deadline(order.paid_at)
    order.items.update(accept_by=deadline)
    sellers = {}
    for i in order.items.select_related('seller__user'):
        sellers.setdefault(i.seller_id, (i.seller, []))[1].append(i)
    for seller, items in sellers.values():
        lang = lang_of(seller.user)
        lines = '\n'.join(f'• {i.product_name} × {i.qty.normalize():f}' for i in items[:15])
        courier = items[0].delivery_by == 'bmg'
        n = notify(seller.user, 'seller_new_order', seller_buttons(order.id, 'new'), n=order.id, items=lines,
                   where=_where(order, lang), when=_when(order, lang),
                   deadline=timezone.localtime(deadline).strftime('%H:%M %d.%m') if deadline else '—')
        if courier:
            n.text += '\n\n' + pick(WORDS, 'courier', lang)
            n.save(update_fields=['text'])
            notify_ops('ops_courier_task', OPS.format(
                n=order.id, seller=seller.company_name, seller_phone=seller.contact_phone or '—',
                seller_address=seller.legal_address or '—', items=lines, where=_where(order, 'ru'),
                when=_when(order, 'ru')))
    notify(order.client, 'client_paid', n=order.id)
    bonus = getattr(order, 'prorab_bonus', None)      # set when a builder's link brought the client
    if bonus is not None:
        notify(bonus.prorab.user, 'prorab_order', n=order.id, percent=f'{bonus.percent.normalize():f}')


def _locked(order_id, seller):
    order = Order.objects.select_for_update().get(pk=order_id)
    items = _seller_items(order, seller)
    if not items:
        raise OrderError('not_found')
    if order.status != 'paid':
        raise OrderError('invalid_state')
    return order, items


@transaction.atomic
def accept(order_id, seller):
    order, items = _locked(order_id, seller)
    if any(i.seller_status != 'new' for i in items):
        raise OrderError('invalid_state')
    OrderItem.objects.filter(pk__in=[i.pk for i in items]).update(seller_status='accepted', accepted_at=timezone.now())
    crm.emit(order, 'order.updated')
    notify(order.client, 'client_accepted', seller=seller.company_name, n=order.id)
    return order


@transaction.atomic
def ship(order_id, seller):
    order, items = _locked(order_id, seller)
    if any(i.seller_status not in OPEN for i in items):
        raise OrderError('invalid_state')
    now = timezone.now()
    OrderItem.objects.filter(pk__in=[i.pk for i in items], accepted_at__isnull=True).update(accepted_at=now)
    OrderItem.objects.filter(pk__in=[i.pk for i in items]).update(seller_status='shipping')
    crm.emit(order, 'order.updated')
    notify(order.client, 'client_shipping', seller=seller.company_name, n=order.id)
    return order


@transaction.atomic
def deliver(order_id, seller):
    """Delivered: the existing fulfil flow (seller payable after client confirmation, cash commission)."""
    order, items = _locked(order_id, seller)
    if any(i.seller_status not in OPEN + ('shipping',) for i in items):
        raise OrderError('invalid_state')
    now = timezone.now()
    OrderItem.objects.filter(pk__in=[i.pk for i in items], accepted_at__isnull=True).update(accepted_at=now)
    OrderItem.objects.filter(pk__in=[i.pk for i in items]).update(seller_status='delivered')
    order = fulfill(order_id, seller)
    from django.conf import settings
    url = f'{settings.SITE_URL.rstrip("/")}/{lang_of(order.client)}/account'
    notify(order.client, 'client_delivered', seller=seller.company_name, n=order.id, url=url)
    return order


@transaction.atomic
def reject(order_id, seller, reason, timeout=False):
    """The seller cannot fulfil (or did not answer): its part is refunded to the client's balance at once, the deal is
    reversed, stock returns (or is zeroed when the seller says it is out of stock). Counts against the seller."""
    if reason not in REJECT_REASONS + ('timeout',):
        raise OrderError('invalid_request')
    order, items = _locked(order_id, seller)
    if any(i.seller_status not in OPEN for i in items):
        raise OrderError('invalid_state')
    already = order.refunds.aggregate(s=Sum('amount'))['s'] or Decimal('0')
    held = deals.refund_seller(order, seller)
    others_open = [i for i in order.items.all() if i.seller_id != seller.id and i.seller_status != 'rejected']
    if not others_open:      # last part: return everything left, no rounding residue
        amount = order.amount_paid - already
    else:
        courier = sum((i.bmg_delivery_cost for i in items), Decimal('0'))     # BMG will not pick this part up
        amount = min((Decimal(held) if held is not None else q(0)) + courier, order.amount_paid - already)
    for i in items:
        if i.offer_id:
            if reason == 'out_of_stock':
                Offer.objects.filter(pk=i.offer_id).update(stock=0)
            else:
                Offer.objects.filter(pk=i.offer_id).update(stock=F('stock') + i.qty)
    OrderItem.objects.filter(pk__in=[i.pk for i in items]).update(seller_status='rejected', reject_reason=reason)
    if amount > 0:
        wallet.change(order.client, amount, 'refund', order_id=order.id, ref='seller_part')
    Refund.objects.create(order=order, seller=seller, fault='seller', amount=amount)
    if not others_open:
        order.status, order.cancelled_at, order.cancel_reason = 'cancelled', timezone.now(), 'seller_rejected'
        order.save(update_fields=['status', 'cancelled_at', 'cancel_reason'])
        if amount > 0:
            crm.emit(order, 'order.refunded')
        crm.emit(order, 'order.cancelled')
    elif all(i.fulfilled for i in others_open):
        order.status, order.completed_at = 'completed', timezone.now()
        order.save(update_fields=['status', 'completed_at'])
        crm.emit(order, 'order.completed')
    else:
        crm.emit(order, 'order.updated')
    lang = lang_of(order.client)
    notify(order.client, 'client_rejected', seller=seller.company_name, n=order.id,
           reason=pick(REASONS, reason, lang), amount=_money(amount))
    if timeout:
        notify(seller.user, 'seller_timeout', n=order.id)
    return order


def expire_unaccepted(now=None):
    """Paid orders a seller did not accept before its deadline: that seller's part is cancelled and refunded."""
    now = now or timezone.now()
    rows = OrderItem.objects.filter(seller_status='new', accept_by__lt=now, order__status='paid') \
        .values_list('order_id', 'seller_id').distinct()[:500]
    from apps.sellers.models import Seller
    n = 0
    for order_id, seller_id in list(rows):
        try:
            reject(order_id, Seller.objects.get(pk=seller_id), 'timeout', timeout=True)
            n += 1
        except OrderError:
            continue
    return n


def stage(items):
    """One word for the client: where the order (or one seller's part of it) is."""
    st = {i.seller_status for i in items}
    if st == {'rejected'}:
        return 'rejected'
    st.discard('rejected')
    for s in ('new', 'accepted', 'shipping'):
        if st == {s}:
            return s
    if st == {'delivered'}:
        return 'delivered'
    return 'partly_delivered' if 'delivered' in st else 'in_progress'
