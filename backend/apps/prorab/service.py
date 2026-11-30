"""Prorab programme rules. Everything here is a no-op while `feature_prorab` is off.

Bonus = goods actually delivered x the builder's rate, capped at what BMG itself earned on the order (commission and
service fee), so a bonus can never cost BMG more than the order brought in. Credited `prorab_hold_days` after the order
is completed (the refund window), never before; an order cancelled meanwhile voids it."""
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.models import Setting

from .models import Bonus, Ledger, Payout, ProrabProfile, Referral

CENT = Decimal('0.01')


def on():
    return bool(Setting.get('feature_prorab'))


def q(v):
    return Decimal(v).quantize(CENT, ROUND_HALF_UP)


def launch_until():
    try:
        return date.fromisoformat(str(Setting.get('prorab_launch_until') or ''))
    except ValueError:
        return None


def rate(profile, day=None):
    """The builder's bonus percent on `day`: the launch rate for launch partners until the launch date, else base."""
    day = day or timezone.localdate()
    until = launch_until()
    if profile.launch_partner and until and day <= until:
        return Decimal(str(Setting.get('prorab_launch_bonus_percent')))
    return Decimal(str(Setting.get('prorab_bonus_percent')))


def approved(user):
    p = getattr(user, 'prorab', None) if user is not None else None
    return p if p is not None and p.status == 'approved' else None


@transaction.atomic
def approve(profile):
    """Staff approve a builder. The first `prorab_launch_slots` approved before the launch date become launch partners."""
    profile = ProrabProfile.objects.select_for_update().get(pk=profile.pk)
    if profile.status == 'approved':
        return profile
    until = launch_until()
    slots = int(Setting.get('prorab_launch_slots') or 0)
    taken = ProrabProfile.objects.filter(launch_partner=True).count()
    profile.launch_partner = bool(until and timezone.localdate() <= until and taken < slots)
    profile.status, profile.approved_at = 'approved', timezone.now()
    profile.save(update_fields=['status', 'approved_at', 'launch_partner'])
    from apps.notify.service import notify
    notify(profile.user, 'prorab_approved', percent=f'{rate(profile).normalize():f}')
    return profile


def same_person(client, prorab_user):
    """Self-referral: the builder ordering through his own link is not a referral (he has the prorab tariff instead)."""
    if client.pk == prorab_user.pk:
        return True
    if client.phone and client.phone == prorab_user.phone:
        return True
    return bool(client.registration_ip and client.registration_ip == prorab_user.registration_ip)


def refer(client, share):
    """A client asked to order from a builder's estimate link. Returns the referral, or None when it does not count."""
    if not on():
        return None
    profile = approved(share.user)
    if profile is None or same_person(client, share.user):
        return None
    days = int(Setting.get('prorab_referral_days') or 60)
    return Referral.objects.create(client=client, prorab=profile, share=share,
                                   expires_at=timezone.now() + timedelta(days=days))


def attribute(order):
    """Called when an order is created: tie it to the client's newest live referral (pending bonus)."""
    if not on():
        return None
    ref = Referral.objects.filter(client=order.client, expires_at__gt=timezone.now(), prorab__status='approved') \
        .select_related('prorab__user').order_by('-created_at', '-id').first()
    if ref is None or same_person(order.client, ref.prorab.user):
        return None
    return Bonus.objects.create(order=order, prorab=ref.prorab, percent=rate(ref.prorab))


def fee_percent(user, pct):
    """The prorab tariff: a builder with `prorab_tariff_min_orders` completed orders in 30 days pays the lower fee."""
    if not on() or approved(user) is None:
        return pct
    from apps.orders.models import Order
    n = Order.objects.filter(client=user, status='completed',
                             completed_at__gte=timezone.now() - timedelta(days=30)).count()
    if n < int(Setting.get('prorab_tariff_min_orders') or 0):
        return pct
    return min(pct, Decimal(str(Setting.get('prorab_tariff_fee_percent'))))


def bmg_earned(order, delivered):
    if order.payment_mode == 'full':
        commission = sum((i.commission_amount for i in delivered), Decimal('0'))
    else:
        pct = Decimal(str(Setting.get('cash_commission_percent')))
        commission = q(sum((i.line_total for i in delivered), Decimal('0')) * pct / 100)
    return commission + order.prepayment


@transaction.atomic
def settle(bonus_id, now=None):
    """Credit or void one pending bonus whose hold has passed. Idempotent."""
    b = Bonus.objects.select_for_update().select_related('order', 'prorab__user').get(pk=bonus_id)
    if b.status != 'pending':
        return b
    order = b.order
    if order.status == 'cancelled':
        b.status, b.void_reason = 'void', 'order_cancelled'
        b.save(update_fields=['status', 'void_reason'])
        return b
    hold = int(Setting.get('prorab_hold_days') or 0)
    if order.status != 'completed' or order.completed_at is None \
            or order.completed_at > (now or timezone.now()) - timedelta(days=hold):
        return b
    delivered = [i for i in order.items.all() if i.seller_status == 'delivered' or i.fulfilled]
    goods = sum((i.line_total for i in delivered), Decimal('0'))
    amount = min(q(goods * b.percent / 100), bmg_earned(order, delivered))
    if amount <= 0:
        b.status, b.void_reason = 'void', 'nothing_earned'
        b.save(update_fields=['status', 'void_reason'])
        return b
    b.status, b.amount, b.credited_at = 'credited', amount, timezone.now()
    b.save(update_fields=['status', 'amount', 'credited_at'])
    Ledger.objects.create(prorab=b.prorab, kind='bonus', amount=amount, bonus=b)
    from apps.notify.service import notify
    notify(b.prorab.user, 'prorab_bonus', n=order.id, amount=f'{int(amount):,}'.replace(',', ' ') + ' UZS')
    return b


def settle_due(now=None):
    """Called by the 5-minute timer. Settles even when the switch is off, so earned bonuses are never lost."""
    hold = int(Setting.get('prorab_hold_days') or 0)
    cutoff = (now or timezone.now()) - timedelta(days=hold)
    ids = list(Bonus.objects.filter(status='pending').filter(
        order__status__in=['completed', 'cancelled']).exclude(
        order__status='completed', order__completed_at__gt=cutoff).values_list('pk', flat=True)[:500])
    for pk in ids:
        settle(pk, now)
    return len(ids)


def balance(profile):
    total = profile.ledger.aggregate(s=Sum('amount'))['s'] or Decimal('0')
    return q(total)


class PayoutError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


@transaction.atomic
def request_payout(profile, amount):
    profile = ProrabProfile.objects.select_for_update().get(pk=profile.pk)
    if profile.status != 'approved':
        raise PayoutError('forbidden')
    if not (len(profile.card_number) == 16 and profile.card_holder):
        raise PayoutError('card_required')
    if profile.payouts.filter(status='requested').exists():
        raise PayoutError('payout_pending')
    if amount < Decimal(str(Setting.get('prorab_payout_min') or 0)) or amount > balance(profile):
        raise PayoutError('invalid_amount')
    p = Payout.objects.create(prorab=profile, amount=q(amount), card_number=profile.card_number,
                              card_holder=profile.card_holder)
    Ledger.objects.create(prorab=profile, kind='payout', amount=-q(amount), payout=p)
    return p


@transaction.atomic
def decide_payout(payout_id, paid, staff_user):
    p = Payout.objects.select_for_update().get(pk=payout_id)
    if p.status != 'requested':
        raise PayoutError('invalid_state')
    p.status, p.processed_at, p.processed_by = ('paid' if paid else 'rejected'), timezone.now(), staff_user
    p.save(update_fields=['status', 'processed_at', 'processed_by'])
    if not paid:
        Ledger.objects.create(prorab=p.prorab, kind='payout_back', amount=p.amount, payout=p)
    return p


def luhn_ok(number):
    digits = [int(c) for c in number]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0
