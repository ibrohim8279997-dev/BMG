"""Superadmin: orders, refunds, BMG courier deliveries."""
from rest_framework.response import Response

from apps.audit.models import log as audit
from apps.orders import services as osvc
from apps.orders.models import Order

from .views import AdminBase


class AdminOrders(AdminBase):
    required_perm = 'orders'

    def get(self, request):
        from apps.orders.lifecycle import stage
        out = []
        for o in Order.objects.prefetch_related('items__seller').order_by('-id')[:200]:
            parts = {}
            for i in o.items.all():
                parts.setdefault(i.seller_id, []).append(i)
            out.append({'id': o.id, 'status': o.status, 'client_id': o.client_id, 'total': str(o.total),
                        'amount_paid': str(o.amount_paid), 'payment_mode': o.payment_mode, 'prepayment': str(o.prepayment),
                        'bmg_delivery_total': str(o.bmg_delivery_total), 'city': o.city, 'address': o.address,
                        'created_at': o.created_at,
                        'parts': [{'seller_id': sid, 'seller': p[0].seller.company_name, 'stage': stage(p),
                                   'delivery_by': p[0].delivery_by, 'accept_by': p[0].accept_by}
                                  for sid, p in parts.items()]})
        return Response(out)


class AdminCourierDelivered(AdminBase):
    """The BMG courier handed a seller's part to the client: same effect as the seller marking it delivered."""
    required_perm = 'orders'

    def post(self, request, pk):
        from apps.orders import lifecycle
        from apps.sellers.models import Seller
        seller = Seller.objects.filter(pk=request.data.get('seller_id') if str(request.data.get('seller_id')).isdigit() else 0).first()
        if seller is None or not Order.objects.filter(pk=pk, items__seller=seller, items__delivery_by='bmg').exists():
            return Response(status=404)
        try:
            lifecycle.deliver(pk, seller)
        except osvc.OrderError as e:
            return Response({'error': e.code}, status=400)
        audit(request, 'courier_delivered', object_type='order', object_id=pk, seller_id=seller.id)
        return Response({'ok': True})


class AdminRefund(AdminBase):
    required_perm = 'refunds'

    def post(self, request, pk):
        try:
            r = osvc.refund_order(pk, request.data.get('fault'), request.user)
        except Order.DoesNotExist:
            return Response(status=404)
        except osvc.OrderError as e:
            return Response({'error': e.code}, status=400)
        audit(request, 'refund_processed', object_type='order', object_id=pk, fault=r.fault, amount=str(r.amount))
        return Response({'amount': str(r.amount), 'due_by': r.due_by, 'reserve_until': r.reserve_until})
