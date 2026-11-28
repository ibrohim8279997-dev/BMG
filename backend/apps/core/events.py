"""Funnel events from the browser and the funnel report for staff."""
import hashlib
import re
from datetime import timedelta

from django.db.models import Count
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Event, track
from .utils import throttle

CLIENT_STEPS = ('calc_started', 'calc_done', 'add_to_cart', 'checkout_open')
SID = re.compile(r'^[a-f0-9]{32}$')


class Track(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [throttle('events')]

    def post(self, request):
        d = request.data if isinstance(request.data, dict) else {}
        name, sid = d.get('name'), str(d.get('sid') or '')
        if name not in CLIENT_STEPS or not SID.match(sid):
            return Response({'error': 'invalid_request'}, status=400)
        user = request.user if request.user.is_authenticated else None
        props = {k: str(v)[:40] for k, v in (d.get('props') or {}).items() if k in ('type', 'zones', 'lang')} \
            if isinstance(d.get('props'), dict) else {}
        track(name, user=user, actor=hashlib.sha256(sid.encode()).hexdigest(), **props)
        return Response(status=204)


def funnel(days=30):
    since = timezone.now() - timedelta(days=days)
    rows = dict(Event.objects.filter(created_at__gte=since).values_list('name')
                .annotate(n=Count('actor', distinct=True)).values_list('name', 'n'))
    steps = [{'step': s, 'actors': rows.get(s, 0)} for s in Event.STEPS]
    first = steps[0]['actors'] or 0
    for i, s in enumerate(steps):
        prev = steps[i - 1]['actors'] if i else 0
        s['from_prev'] = round(100 * s['actors'] / prev, 1) if i and prev else None
        s['from_start'] = round(100 * s['actors'] / first, 1) if first else None
    return {'days': days, 'steps': steps}
