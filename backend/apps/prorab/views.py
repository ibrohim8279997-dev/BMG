"""Builder cabinet API and ordering from an estimate link (behind `feature_prorab`)."""
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.calculator.models import EstimateShare
from apps.core.models import Setting
from apps.core.permissions import IsClient
from apps.core.utils import throttle

from . import service as s
from .models import ProrabProfile, Referral


def off():
    return Response({'error': 'feature_off'}, status=404)


def money(v):
    return str(s.q(v))


def mask_card(n):
    return f'**** {n[-4:]}' if n else ''


def profile_payload(p):
    return {'name': p.name, 'city': p.city, 'about': p.about, 'status': p.status, 'launch_partner': p.launch_partner,
            'card': mask_card(p.card_number), 'card_holder': p.card_holder,
            'rate_percent': str(s.rate(p)) if p.status == 'approved' else None}


def rules():
    return {k: Setting.get(f'prorab_{k}') for k in ('bonus_percent', 'launch_bonus_percent', 'launch_until',
                                                    'hold_days', 'referral_days', 'payout_min',
                                                    'tariff_fee_percent', 'tariff_min_orders')}


class Me(APIView):
    """GET: profile, balance, rules and the builder's estimate links with how many clients ordered from each.
    POST: apply (first time) or update the profile and the payout card."""
    permission_classes = [IsClient]

    def get(self, request):
        if not s.on():
            return off()
        p = getattr(request.user, 'prorab', None)
        if p is None:
            return Response({'profile': None, 'rules': rules()})
        shares = []
        for x in request.user.estimate_shares.filter(revoked=False).order_by('-id')[:50]:
            clients = Referral.objects.filter(share=x).values_list('client_id', flat=True)
            shares.append({'id': x.id, 'token': x.token, 'title': x.title, 'views': x.views,
                           'markup_percent': str(x.markup_percent), 'referrals': len(set(clients)),
                           'orders': p.bonuses.filter(order__client_id__in=set(clients)).exclude(status='void').count()})
        bonuses = p.bonuses.all()
        return Response({
            'profile': profile_payload(p), 'rules': rules(), 'balance': money(s.balance(p)),
            'pending': money(sum((b.order.goods_total * b.percent / 100 for b in bonuses.filter(status='pending')
                                  .select_related('order')), Decimal('0'))),
            'earned': money(sum((b.amount for b in bonuses.filter(status='credited')), Decimal('0'))),
            'orders': bonuses.exclude(status='void').count(),
            'payout_requested': p.payouts.filter(status='requested').exists(),
            'shares': shares})

    def post(self, request):
        if not s.on():
            return off()
        d = request.data if isinstance(request.data, dict) else {}
        name, city = str(d.get('name') or '').strip(), str(d.get('city') or '').strip()
        about = str(d.get('about') or '').strip()[:1000]
        card = ''.join(ch for ch in str(d.get('card_number') or '') if ch.isdigit())
        holder = str(d.get('card_holder') or '').strip()[:120]
        if not (2 <= len(name) <= 120 and 2 <= len(city) <= 80):
            return Response({'error': 'invalid_request'}, status=400)
        if card and not (len(card) == 16 and s.luhn_ok(card) and len(holder) >= 3):
            return Response({'error': 'invalid_card'}, status=400)
        p = getattr(request.user, 'prorab', None)
        if p is None:
            p = ProrabProfile(user=request.user)
        if p.status == 'blocked':
            return Response({'error': 'forbidden'}, status=403)
        p.name, p.city, p.about = name, city, about
        if card:
            p.card_number, p.card_holder = card, holder
        p.save()
        return Response(profile_payload(p), status=201)


class Orders(APIView):
    """Orders the builder brought: number, date, status, goods, bonus. No client name or phone is ever shown."""
    permission_classes = [IsClient]

    def get(self, request):
        if not s.on():
            return off()
        p = getattr(request.user, 'prorab', None)
        if p is None:
            return Response([])
        out = []
        for b in p.bonuses.select_related('order').order_by('-id')[:200]:
            o = b.order
            out.append({'number': o.number, 'created_at': o.created_at, 'city': o.city, 'order_status': o.status,
                        'goods_total': money(o.goods_total), 'percent': str(b.percent), 'status': b.status,
                        'amount': money(b.amount if b.status == 'credited' else o.goods_total * b.percent / 100),
                        'void_reason': b.void_reason, 'completed_at': o.completed_at})
        return Response(out)


class Ledger(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        if not s.on():
            return off()
        p = getattr(request.user, 'prorab', None)
        if p is None:
            return Response([])
        return Response([{'kind': e.kind, 'amount': money(e.amount), 'created_at': e.created_at}
                         for e in p.ledger.order_by('-id')[:200]])


class PayoutView(APIView):
    permission_classes = [IsClient]

    def post(self, request):
        if not s.on():
            return off()
        p = getattr(request.user, 'prorab', None)
        if p is None:
            return Response({'error': 'forbidden'}, status=403)
        try:
            amount = Decimal(str(request.data.get('amount')))
        except (InvalidOperation, AttributeError):
            return Response({'error': 'invalid_amount'}, status=400)
        if not amount.is_finite():
            return Response({'error': 'invalid_amount'}, status=400)
        try:
            payout = s.request_payout(p, amount)
        except s.PayoutError as e:
            return Response({'error': e.code}, status=400)
        return Response({'id': payout.id, 'amount': money(payout.amount), 'status': payout.status}, status=201)


class OrderFromEstimate(APIView):
    """Decision 2A: the client orders the builder's estimate at the sellers' real prices (the markup is not charged);
    the order is attributed to the builder, who earns a bonus instead. Fills the client's cart with the best offers."""
    permission_classes = [IsClient]
    throttle_classes = [throttle('calc_preview')]

    def post(self, request, token):
        if not s.on():
            return off()
        share = get_object_or_404(EstimateShare.objects.select_related('user'), token=token[:40], revoked=False)
        from apps.calculator.service import NormsUnavailable, calculate
        from apps.calculator.views import parse_object
        raw = dict(share.params)
        zones = raw.pop('zones', [])
        p = parse_object(raw)
        if p is None:
            return Response(status=404)
        try:
            res = calculate(SimpleNamespace(**p), zones, share.user)
        except NormsUnavailable:
            return Response({'error': 'norms_unavailable'}, status=503)
        from apps.catalog.models import live_offers
        from apps.orders.models import CartItem
        added = skipped = 0
        with transaction.atomic():
            for ln in res['lines']:
                b = ln.get('best')
                try:
                    qty = Decimal(str(b['qty'])) if b else None
                except InvalidOperation:
                    qty = None
                offer = live_offers().filter(pk=b.get('offer_id')).first() if b and b.get('offer_id') else None
                if offer is None or qty is None or qty <= 0 or qty > offer.stock:
                    skipped += 1
                    continue
                CartItem.objects.update_or_create(user=request.user, offer=offer, defaults={'qty': qty})
                added += 1
            ref = s.refer(request.user, share) if added else None
        return Response({'added': added, 'skipped': skipped, 'city': p.get('city'), 'referred': ref is not None},
                        status=201 if added else 400)
