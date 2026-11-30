"""Web Push: the same messages as Telegram, also to the user's browsers, when feature_web_push is on and VAPID keys
are set. Needs the optional package pywebpush (see requirements.txt); without it push is skipped, never an error."""
import json
import logging
from urllib.parse import urlparse

from django.conf import settings
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import PushSubscription

log = logging.getLogger(__name__)


def enabled():
    from apps.core.models import Setting
    return bool(Setting.get('feature_web_push') and settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def send(user, text, url='/'):
    if user is None or not enabled():
        return 0
    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        log.warning('pywebpush is not installed: push skipped')
        return 0
    sent = 0
    for s in PushSubscription.objects.filter(user=user):
        try:
            webpush({'endpoint': s.endpoint, 'keys': {'p256dh': s.p256dh, 'auth': s.auth}},
                    json.dumps({'title': 'BMG', 'body': text[:300], 'url': url}),
                    vapid_private_key=settings.VAPID_PRIVATE_KEY, vapid_claims={'sub': settings.VAPID_SUBJECT}, timeout=10)
            sent += 1
        except WebPushException as e:
            if getattr(e.response, 'status_code', None) in (404, 410):    # the browser unsubscribed
                s.delete()
        except Exception:
            log.exception('push failed')
    return sent


class PushKey(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({'key': settings.VAPID_PUBLIC_KEY if enabled() else ''})


class Subscriptions(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):      # session auth: DRF enforces CSRF
        if not enabled():
            return Response({'error': 'feature_off'}, status=404)
        d = request.data if isinstance(request.data, dict) else {}
        endpoint, keys = str(d.get('endpoint') or ''), d.get('keys') if isinstance(d.get('keys'), dict) else {}
        u = urlparse(endpoint)
        p256dh, auth = str(keys.get('p256dh') or ''), str(keys.get('auth') or '')
        if u.scheme != 'https' or not u.netloc or len(endpoint) > 500 or not (20 <= len(p256dh) <= 200) \
                or not (8 <= len(auth) <= 60):
            return Response({'error': 'invalid_request'}, status=400)
        PushSubscription.objects.update_or_create(endpoint=endpoint, defaults={
            'user': request.user, 'p256dh': p256dh, 'auth': auth})
        return Response(status=201)

    def delete(self, request):
        PushSubscription.objects.filter(user=request.user, endpoint=str(request.data.get('endpoint') or '')).delete()
        return Response(status=204)
