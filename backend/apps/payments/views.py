from decimal import Decimal, InvalidOperation

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsClient
from apps.core.utils import throttle

from .click import pay_url
from .models import TopUp, Wallet


class WalletView(APIView):
    def get(self, request):
        w, _ = Wallet.objects.get_or_create(user=request.user)
        return Response({'balance': str(w.balance), 'currency': 'UZS',
                         'entries': [{'kind': e.kind, 'amount': str(e.amount), 'order_id': e.order_id,
                                      'at': e.created_at} for e in w.entries.order_by('-id')[:50]]})


class TopUpView(APIView):
    throttle_classes = [throttle('upload')]

    def post(self, request):
        try:
            amount = Decimal(str(request.data.get('amount')))
        except InvalidOperation:
            return Response({'error': 'invalid_request'}, status=400)
        if not amount.is_finite() or not Decimal('1000') <= amount <= Decimal('500000000') \
                or amount != amount.quantize(Decimal('0.01')):
            return Response({'error': 'invalid_request'}, status=400)
        t = TopUp.objects.create(user=request.user, amount=amount)
        return Response({'topup_id': t.id, 'pay_url': pay_url(t)}, status=201)


class OrderInstallment(APIView):
    """The client chooses to pay an unpaid order in installments: returns the operator's page to go to."""
    permission_classes = [IsClient]

    def post(self, request, pk):
        from django.conf import settings
        from django.shortcuts import get_object_or_404
        from apps.orders.models import Order
        from . import installments as inst
        order = get_object_or_404(Order, pk=pk, client=request.user)
        try:
            months = int(request.data.get('months'))
        except (TypeError, ValueError):
            months = 0
        lang = request.data.get('lang') if request.data.get('lang') in ('uz', 'oz', 'ru', 'en') else 'ru'
        try:
            url = inst.apply(order, months, f'{settings.SITE_URL.rstrip("/")}/{lang}/account')
        except inst.ProviderError as e:
            return Response({'error': str(e)}, status=400)
        return Response({'redirect_url': url})


class InstallmentCallback(APIView):
    """Operator -> BMG: application approved or declined. Signature checked by the provider class."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, provider):
        from . import installments as inst
        try:
            app = inst.callback(provider[:20], request.body, request.headers)
        except (inst.ProviderError, ValueError, KeyError):
            return Response({'error': 'invalid_request'}, status=400)
        return Response({'status': app.status})
