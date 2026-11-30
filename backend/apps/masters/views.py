"""Public masters directory (no phone numbers), audited phone reveal for clients, staff management."""
from decimal import Decimal, InvalidOperation

from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import log as audit
from apps.core.models import Setting
from apps.core.permissions import IsClient
from apps.core.utils import throttle

from .models import WORK_UNIT, WORKS, Master, MasterPrice


def on():
    return bool(Setting.get('feature_masters'))


def public(m):
    return {'id': m.id, 'name': m.name, 'city': m.city, 'about': m.about, 'verified': m.verified,
            'prices': [{'work': p.work, 'price': str(p.price), 'unit': WORK_UNIT.get(p.work, 'm2')} for p in m.prices.all()]}


class Masters(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        if not on():
            return Response({'error': 'feature_off'}, status=404)
        qs = Master.objects.filter(active=True).prefetch_related('prices').order_by('-verified', 'name')
        city, work = request.query_params.get('city', '').strip()[:80], request.query_params.get('work', '')
        if city:
            qs = qs.filter(city__iexact=city)
        if work in WORKS:
            qs = qs.filter(prices__work=work).distinct()
        return Response([public(m) for m in qs[:200]])


class MasterPhone(APIView):
    permission_classes = [IsClient]
    throttle_classes = [throttle('reveal')]

    def post(self, request, pk):
        if not on():
            return Response({'error': 'feature_off'}, status=404)
        m = get_object_or_404(Master, pk=pk, active=True)
        key = f'reveals:{request.user.pk}:{timezone.localdate().isoformat()}'      # same daily cap as sellers
        cache.add(key, 0, 86400)
        if cache.incr(key) > int(Setting.get('phone_reveals_per_day')):
            return Response({'error': 'too_many_requests'}, status=429)
        audit(request, 'master_phone_revealed', object_type='master', object_id=m.id)
        return Response({'phone': m.phone})


def clean(d):
    """Validated master fields + prices from a staff form. Returns (fields, prices, error)."""
    name, phone, city = (str(d.get(k) or '').strip() for k in ('name', 'phone', 'city'))
    if not (2 <= len(name) <= 120 and 7 <= len(phone) <= 20 and 2 <= len(city) <= 80):
        return None, None, 'invalid_request'
    prices = {}
    for row in d.get('prices') or []:
        if not isinstance(row, dict) or row.get('work') not in WORKS:
            return None, None, 'invalid_request'
        try:
            p = Decimal(str(row.get('price')))
        except InvalidOperation:
            return None, None, 'invalid_request'
        if not p.is_finite() or not Decimal('0') < p < Decimal('1e9'):
            return None, None, 'invalid_request'
        prices[row['work']] = p
    return ({'name': name, 'phone': phone, 'city': city, 'about': str(d.get('about') or '')[:1000],
             'verified': d.get('verified') is True, 'active': d.get('active') is not False}, prices, None)


def staff_payload(m):
    return {**public(m), 'phone': m.phone, 'active': m.active}


def save_master(m, fields, prices):
    with transaction.atomic():
        for k, v in fields.items():
            setattr(m, k, v)
        m.save()
        m.prices.exclude(work__in=prices).delete()
        for work, price in prices.items():
            MasterPrice.objects.update_or_create(master=m, work=work, defaults={'price': price})
    return m
