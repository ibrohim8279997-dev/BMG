"""Estimate links for builders: POST creates a link with a hidden markup, the client opens it without an account.
The client sees materials, quantities and final prices (markup inside each price); sellers and offers are hidden, so
the builder's margin and suppliers stay the builder's business."""
import copy
import secrets
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from types import SimpleNamespace

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsClient
from apps.core.utils import throttle

from .models import EstimateShare
from .service import ZONES, NormsUnavailable, calculate
from .views import parse_object

MAX_SHARES = 200
CENT = Decimal('0.01')


def _clean_zones(z):
    z = list(ZONES) if z is None else z
    if not isinstance(z, list) or not z or not all(isinstance(x, str) for x in z) or not set(z) <= set(ZONES):
        return None
    return list(dict.fromkeys(z))


def with_markup(res, pct):
    """Copy of a calculation with the markup built into every price and the sellers removed."""
    k = Decimal('1') + Decimal(pct) / 100
    out = copy.deepcopy(res)
    out['labour'] = None                 # the builder prices the work himself
    goods = Decimal('0')
    for ln in out['lines']:
        ln['alternatives'] = []
        b = ln['best']
        if not b:
            continue
        unit = (Decimal(b['unit_price']) * k).quantize(CENT, ROUND_HALF_UP)
        line = (unit * Decimal(b['qty'])).quantize(CENT, ROUND_HALF_UP)
        goods += line
        ln['best'] = {'product': b['product'], 'unit': b['unit'], 'qty': b['qty'], 'unit_price': str(unit),
                      'line_total': str(line), 'seller': '', 'delivery': '0', 'unit_mismatch': b['unit_mismatch'],
                      'assumed_pack': b['assumed_pack']}
    delivery = (Decimal(out['delivery_total']) * k).quantize(CENT, ROUND_HALF_UP)
    out['goods_total'], out['delivery_total'] = str(goods), str(delivery)
    out['total'] = str(goods + delivery)
    return out


def _params(d):
    p = parse_object(d)
    zones = _clean_zones(d.get('zones'))
    if p is None or zones is None:
        return None
    return {**{k: (str(v) if isinstance(v, Decimal) else v) for k, v in p.items()}, 'zones': zones}


def _result(share):
    raw = dict(share.params)
    zones = raw.pop('zones')
    p = parse_object(raw)
    if p is None:
        return None, None
    obj = SimpleNamespace(**p)
    return obj, with_markup(calculate(obj, zones, share.user), share.markup_percent)


class Shares(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        return Response([{'id': s.id, 'token': s.token, 'title': s.title, 'markup_percent': str(s.markup_percent),
                          'views': s.views, 'created_at': s.created_at}
                         for s in request.user.estimate_shares.filter(revoked=False).order_by('-id')[:50]])

    def post(self, request):
        d = request.data if isinstance(request.data, dict) else {}
        params = _params(d)
        try:
            markup = Decimal(str(d.get('markup_percent', 0) or 0)).quantize(CENT)
        except InvalidOperation:
            markup = None
        if params is None or markup is None or not Decimal('0') <= markup <= Decimal('100'):
            return Response({'error': 'invalid_request'}, status=400)
        if request.user.estimate_shares.filter(revoked=False).count() >= MAX_SHARES:
            return Response({'error': 'too_many_shares'}, status=400)
        s = EstimateShare.objects.create(token=secrets.token_urlsafe(18), user=request.user, params=params,
                                         markup_percent=markup, title=str(d.get('title') or '').strip()[:120])
        return Response({'id': s.id, 'token': s.token}, status=201)


class ShareRevoke(APIView):
    permission_classes = [IsClient]

    def delete(self, request, pk):
        s = get_object_or_404(EstimateShare, pk=pk, user=request.user)
        s.revoked = True
        s.save(update_fields=['revoked'])
        return Response(status=204)


class SharedEstimate(APIView):
    """Public: the client's view of a builder's estimate."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [throttle('calc_preview')]

    def get(self, request, token):
        s = EstimateShare.objects.filter(token=token[:40], revoked=False).select_related('user').first()
        if s is None:
            return Response(status=404)
        try:
            obj, res = _result(s)
        except NormsUnavailable:
            return Response({'error': 'norms_unavailable'}, status=503)
        if res is None:
            return Response(status=404)
        EstimateShare.objects.filter(pk=s.pk).update(views=s.views + 1)
        if request.query_params.get('file') == 'pdf':      # not ?format=: DRF reserves it
            from . import export
            from apps.core.lang import clean
            lang = clean(request.query_params.get('lang'))
            resp = HttpResponse(export.pdf(obj, res, lang), content_type=export.MIME['pdf'])
            resp['Content-Disposition'] = f'attachment; filename="{export.filename(obj, "pdf")}"'
            resp['Cache-Control'] = 'no-store'
            return resp
        res['title'] = s.title
        res['object'] = {k: v for k, v in s.params.items() if k in ('type', 'area', 'floors', 'rooms', 'city')}
        return Response(res)
