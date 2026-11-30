"""Staff: builder applications, approval/blocking, payouts, and the share of orders builders bring."""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response

from apps.audit.models import log as audit
from apps.orders.models import Order
from apps.prorab import service as s
from apps.prorab.models import Bonus, Payout, ProrabProfile

from .views import AdminBase


def row(p):
    credited = p.bonuses.filter(status='credited').aggregate(x=Sum('amount'))['x'] or Decimal('0')
    return {'id': p.id, 'name': p.name, 'city': p.city, 'about': p.about, 'status': p.status, 'phone': p.user.phone,
            'launch_partner': p.launch_partner, 'rate_percent': str(s.rate(p)) if p.status == 'approved' else None,
            'orders': p.bonuses.exclude(status='void').count(), 'credited': str(credited),
            'balance': str(s.balance(p)), 'created_at': p.created_at, 'approved_at': p.approved_at}


class Prorabs(AdminBase):
    required_perm = 'sellers'

    def get(self, request):
        qs = ProrabProfile.objects.select_related('user').order_by('-id')
        st = request.query_params.get('status')
        if st in ('pending', 'approved', 'blocked'):
            qs = qs.filter(status=st)
        since = timezone.now() - timedelta(days=30)
        orders = Order.objects.filter(created_at__gte=since).exclude(status__in=['pending_payment', 'cancelled'])
        total = orders.count()
        via = orders.filter(prorab_bonus__isnull=False).count()
        return Response({'prorabs': [row(p) for p in qs[:300]], 'on': s.on(),
                         'share_30d': {'orders': total, 'via_prorab': via,
                                       'percent': str(round(via * 100 / total, 1)) if total else '0'}})


class ProrabDetail(AdminBase):
    required_perm = 'sellers'

    def put(self, request, pk):
        p = get_object_or_404(ProrabProfile, pk=pk)
        st = request.data.get('status') if isinstance(request.data, dict) else None
        if st == 'approved':
            p = s.approve(p)
        elif st == 'blocked':
            p.status = 'blocked'
            p.save(update_fields=['status'])
            # pending bonuses of a blocked builder are voided; credited money stays payable
            Bonus.objects.filter(prorab=p, status='pending').update(status='void', void_reason='blocked')
        else:
            return Response({'error': 'invalid_request'}, status=400)
        audit(request, f'prorab_{st}', object_type='prorab', object_id=p.id)
        return Response(row(p))


class ProrabPayouts(AdminBase):
    required_perm = 'finance'

    def get(self, request, pk=None):
        qs = Payout.objects.select_related('prorab').order_by('-id')
        st = request.query_params.get('status')
        if st in ('requested', 'paid', 'rejected'):
            qs = qs.filter(status=st)
        return Response([{'id': x.id, 'prorab': x.prorab.name, 'amount': str(x.amount), 'card_number': x.card_number,
                          'card_holder': x.card_holder, 'status': x.status, 'created_at': x.created_at,
                          'processed_at': x.processed_at} for x in qs[:300]])

    def post(self, request, pk):
        paid = request.data.get('paid') if isinstance(request.data, dict) else None
        if not isinstance(paid, bool):
            return Response({'error': 'invalid_request'}, status=400)
        try:
            x = s.decide_payout(pk, paid, request.user)
        except Payout.DoesNotExist:
            return Response(status=404)
        except s.PayoutError as e:
            return Response({'error': e.code}, status=400)
        audit(request, 'prorab_payout_paid' if paid else 'prorab_payout_rejected', object_type='prorab_payout',
              object_id=x.id, amount=str(x.amount))
        return Response({'id': x.id, 'status': x.status})
