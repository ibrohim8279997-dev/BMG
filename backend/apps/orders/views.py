import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Offer
from apps.core.permissions import IsClient
from apps.sellers.views import IsApprovedSeller

from . import lifecycle, services as svc
from .services import m
from .models import CartItem, Order, OrderItem, PayoutRequest, SellerLedger


SLOTS = ('', 'morning', 'day', 'evening')


def clean_delivery(data):
    """Delivery address fields from the checkout form. Returns (fields, error_code)."""
    def text(key, n):
        return str(data.get(key) or '').strip()[:n]
    out = {'address': text('address', 300), 'landmark': text('landmark', 200), 'comment': text('comment', 500),
           'contact_phone': text('contact_phone', 20), 'delivery_slot': text('delivery_slot', 8),
           'unloading': data.get('unloading') is True}
    if len(out['address']) < 5:
        return None, 'address_required'
    if out['delivery_slot'] not in SLOTS or (out['contact_phone'] and not re.fullmatch(r'\+?[0-9 ()-]{7,20}', out['contact_phone'])):
        return None, 'invalid_request'
    lat, lng = data.get('lat'), data.get('lng')
    if lat not in (None, '') or lng not in (None, ''):
        try:
            lat, lng = Decimal(str(lat)).quantize(Decimal('0.000001')), Decimal(str(lng)).quantize(Decimal('0.000001'))
        except (InvalidOperation, ValueError):
            return None, 'invalid_request'
        if not (Decimal(-90) <= lat <= 90 and Decimal(-180) <= lng <= 180):
            return None, 'invalid_request'
        out['lat'], out['lng'] = lat, lng
    floor = data.get('floor')
    if floor not in (None, ''):
        if not str(floor).lstrip('-').isdigit() or not -5 <= int(floor) <= 100:
            return None, 'invalid_request'
        out['floor'] = int(floor)
    day = data.get('delivery_date')
    if day:
        try:
            day = date.fromisoformat(str(day)[:10])
        except ValueError:
            return None, 'invalid_request'
        today = timezone.localdate()
        if not today <= day <= today + timedelta(days=60):
            return None, 'invalid_delivery_date'
        out['delivery_date'] = day
    return out, None


def delivery_payload(o):
    return {'address': o.address, 'landmark': o.landmark, 'lat': str(o.lat) if o.lat is not None else None,
            'lng': str(o.lng) if o.lng is not None else None, 'floor': o.floor, 'unloading': o.unloading,
            'delivery_date': o.delivery_date, 'delivery_slot': o.delivery_slot, 'contact_phone': o.contact_phone,
            'comment': o.comment}


def order_payload(o, items=None):
    items = list(o.items.all() if items is None else items)
    parts = {}
    for i in items:
        parts.setdefault(i.seller_id, []).append(i)
    return {'id': o.id, 'status': o.status, 'city': o.city, 'payment_mode': o.payment_mode,
            'goods_total': str(o.goods_total), 'delivery_total': str(o.delivery_total), 'total': str(o.total),
            'prepayment': str(o.prepayment), 'amount_due_online': str(o.amount_due_online),
            'amount_paid': str(o.amount_paid), 'created_at': o.created_at, 'delivery': delivery_payload(o),
            'bmg_delivery_total': str(o.bmg_delivery_total),
            'stage': lifecycle.stage(items) if o.status in ('paid', 'completed') else o.status,
            'refunded': str(sum((r.amount for r in o.refunds.all()), Decimal('0'))),
            'parts': [{'seller_id': sid, 'seller': p[0].seller.company_name, 'stage': lifecycle.stage(p),
                       'delivery_by': p[0].delivery_by,
                       'accept_by': p[0].accept_by, 'reject_reason': p[0].reject_reason} for sid, p in parts.items()],
            'items': [{'id': i.id, 'name': i.product_name, 'qty': str(i.qty), 'unit_price': str(i.unit_price),
                       'seller_id': i.seller_id, 'fulfilled': i.fulfilled, 'received': i.credited,
                       'seller_status': i.seller_status} for i in items]}


class Cart(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        items = request.user.cart.select_related('offer__product', 'offer__seller')
        return Response([{'id': c.id, 'offer_id': c.offer_id, 'name': c.offer.product.name, 'qty': str(c.qty),
                          'unit_price': str(c.offer.price), 'seller': c.offer.seller.company_name,
                          'available': c.offer.active and c.offer.stock >= c.qty} for c in items])

    def post(self, request):
        try:
            qty = Decimal(str(request.data.get('qty')))
        except InvalidOperation:
            return Response({'error': 'invalid_request'}, status=400)
        offer = Offer.objects.filter(pk=request.data.get('offer_id') if str(request.data.get('offer_id')).isdigit() else 0,
                                     active=True, seller__status='approved').first()
        if offer is None or not qty.is_finite() or qty <= 0 or qty > offer.stock:
            return Response({'error': 'invalid_request'}, status=400)
        CartItem.objects.update_or_create(user=request.user, offer=offer, defaults={'qty': qty})
        return Response(status=201)


class CartItemView(APIView):
    permission_classes = [IsClient]

    def delete(self, request, pk):
        get_object_or_404(CartItem, pk=pk, user=request.user).delete()
        return Response(status=204)


class Orders(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        return Response([order_payload(o) for o in request.user.orders.prefetch_related('items__seller', 'refunds')
                         .order_by('-id')[:50]])

    def post(self, request):
        city = str(request.data.get('city', '')).strip()[:80]
        if not city:
            return Response({'error': 'invalid_request'}, status=400)
        delivery, err = clean_delivery(request.data)
        if err:
            return Response({'error': err}, status=400)
        try:
            o = svc.create_order(request.user, city, request.data.get('payment_mode', 'full'),
                                 buyer={'type': request.data.get('buyer_type'), 'inn': request.data.get('buyer_inn'),
                                        'name': request.data.get('buyer_name')}, address=delivery)
        except svc.OrderError as e:
            return Response({'error': e.code}, status=400)
        return Response(order_payload(o), status=201)


class OrderDetail(APIView):
    permission_classes = [IsClient]

    def get(self, request, pk):
        return Response(order_payload(get_object_or_404(Order, pk=pk, client=request.user)))


class CancelOrder(APIView):
    """The client cancels an order that is still waiting for payment; the reserved stock returns."""
    permission_classes = [IsClient]

    def post(self, request, pk):
        get_object_or_404(Order, pk=pk, client=request.user)
        if not svc.cancel_unpaid(pk, user=request.user):
            return Response({'error': 'invalid_state'}, status=400)
        return Response(order_payload(Order.objects.get(pk=pk)))


class ConfirmReceipt(APIView):
    """The client confirms the goods arrived: only then the seller's payable becomes available for payout."""
    permission_classes = [IsClient]

    def post(self, request, pk):
        get_object_or_404(Order, pk=pk, client=request.user)
        try:
            o = svc.confirm_receipt(pk, request.user)
        except svc.OrderError as e:
            return Response({'error': e.code}, status=400)
        return Response(order_payload(o))


class PayOrder(APIView):
    permission_classes = [IsClient]

    def post(self, request, pk):
        get_object_or_404(Order, pk=pk, client=request.user)
        try:
            o = svc.pay_order(request.user, pk)
        except svc.OrderError as e:
            return Response({'error': e.code}, status=402 if e.code == 'insufficient_funds' else 400)
        return Response(order_payload(o))


# ---- seller side (own data only)

class SellerOrders(APIView):
    permission_classes = [IsApprovedSeller]

    def get(self, request):
        seller = request.user.seller
        order_ids = OrderItem.objects.filter(seller=seller, order__status__in=['paid', 'completed', 'cancelled'],
                                             order__paid_at__isnull=False).values_list('order_id', flat=True).distinct()
        out = []
        for o in Order.objects.filter(id__in=order_ids).prefetch_related('items').order_by('-id')[:100]:
            items = [i for i in o.items.all() if i.seller_id == seller.id]   # only this seller's lines
            out.append({'id': o.id, 'status': o.status, 'city': o.city, 'payment_mode': o.payment_mode,
                        'stage': lifecycle.stage(items), 'accept_by': items[0].accept_by,
                        'delivery_by': items[0].delivery_by,
                        'reject_reason': items[0].reject_reason, 'delivery': delivery_payload(o),
                        'items': [{'id': i.id, 'name': i.product_name, 'qty': str(i.qty),
                                   'unit_price': str(i.unit_price), 'fulfilled': i.fulfilled} for i in items]})
        return Response(out)


class SellerFulfill(APIView):
    permission_classes = [IsApprovedSeller]

    def post(self, request, pk):
        if not OrderItem.objects.filter(order_id=pk, seller=request.user.seller).exists():
            return Response(status=404)
        try:
            lifecycle.deliver(pk, request.user.seller)
        except svc.OrderError as e:
            return Response({'error': e.code}, status=400)
        return Response({'ok': True})


class SellerOrderAction(APIView):
    """accept / ship / reject (with reason) the seller's own part of a paid order."""
    permission_classes = [IsApprovedSeller]

    def post(self, request, pk, action):
        seller = request.user.seller
        if not OrderItem.objects.filter(order_id=pk, seller=seller).exists():
            return Response(status=404)
        try:
            if action == 'accept':
                lifecycle.accept(pk, seller)
            elif action == 'ship':
                lifecycle.ship(pk, seller)
            elif action == 'reject':
                lifecycle.reject(pk, seller, str(request.data.get('reason') or ''))
            else:
                return Response(status=404)
        except svc.OrderError as e:
            return Response({'error': e.code}, status=400)
        return Response({'ok': True})


def balance(seller):
    total = SellerLedger.objects.filter(seller=seller).aggregate(s=Sum('amount'))['s'] or Decimal('0')
    pending = PayoutRequest.objects.filter(seller=seller, status='requested').aggregate(s=Sum('amount'))['s'] or Decimal('0')
    return total, pending


class SellerAnalytics(APIView):
    """Internal analytics only; not tax reporting. Margin only when cost prices were provided."""
    permission_classes = [IsApprovedSeller]

    def get(self, request):
        seller = request.user.seller
        items = list(OrderItem.objects.filter(seller=seller, order__status__in=['paid', 'completed'])
                     .select_related('order'))
        revenue = sum((i.line_total for i in items), Decimal('0'))
        data = {'orders': len({i.order_id for i in items}), 'revenue': str(revenue),
                'commission': str(sum((i.commission_amount for i in items), Decimal('0'))), 'top': []}
        by = {}
        for i in items:
            by[i.product_name] = by.get(i.product_name, Decimal('0')) + i.line_total
        data['top'] = [{'name': k, 'revenue': str(v)} for k, v in sorted(by.items(), key=lambda x: -x[1])[:10]]
        with_cost = [i for i in items if i.cost_price is not None]
        if with_cost:   # margin appears only when cost price is known
            data['margin'] = m(sum((i.line_total - i.cost_price * i.qty for i in with_cost), Decimal('0')))
            data['margin_covers_revenue'] = m(sum((i.line_total for i in with_cost), Decimal('0')))
        bal, pending = balance(seller)
        data['payable_balance'] = m(bal - pending)
        data['disclaimer'] = 'internal'
        return Response(data)


class SellerPayout(APIView):
    permission_classes = [IsApprovedSeller]

    @transaction.atomic
    def post(self, request):
        try:
            amount = Decimal(str(request.data.get('amount')))
        except InvalidOperation:
            return Response({'error': 'invalid_request'}, status=400)
        if not amount.is_finite():
            return Response({'error': 'invalid_request'}, status=400)
        amount = svc.q(amount)
        s = request.user.seller
        bal, pending = svc.locked_balance(s.pk)     # row lock: parallel requests cannot all see the same balance
        if amount <= 0 or amount > bal - pending:
            return Response({'error': 'insufficient_funds'}, status=400)
        if not (s.inn and s.bank_account and s.bank_mfo):
            return Response({'error': 'bank_details_required'}, status=400)
        PayoutRequest.objects.create(seller=s, amount=amount)
        return Response(status=201)
