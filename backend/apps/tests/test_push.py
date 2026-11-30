"""Web Push behind a switch: subscriptions validated, messages mirrored to browsers, dead subscriptions removed."""
import sys
import types
from unittest import mock

from django.test import override_settings

from apps.core.models import Setting
from apps.notify import push
from apps.notify.models import PushSubscription

from .base import Base

SUB = {'endpoint': 'https://fcm.googleapis.com/fcm/send/abc', 'keys': {'p256dh': 'B' * 87, 'auth': 'a' * 22}}


class FakeWebPushException(Exception):
    def __init__(self, status):
        super().__init__('gone')
        self.response = types.SimpleNamespace(status_code=status)


@override_settings(VAPID_PUBLIC_KEY='pub', VAPID_PRIVATE_KEY='priv')
class Push(Base):
    def setUp(self):
        super().setUp()
        self.u = self.user()
        self.login(self.u)

    def test_off_by_default(self):
        self.assertEqual(self.api.get('/api/v1/push/key').json()['key'], '')
        self.assertEqual(self.api.post('/api/v1/push/subscriptions', SUB, format='json').status_code, 404)

    def test_subscribe_validates_and_sends(self):
        Setting.objects.create(key='feature_web_push', value=True)
        self.assertEqual(self.api.get('/api/v1/push/key').json()['key'], 'pub')
        bad = {**SUB, 'endpoint': 'http://evil/x'}
        self.assertEqual(self.api.post('/api/v1/push/subscriptions', bad, format='json').status_code, 400)
        self.assertEqual(self.api.post('/api/v1/push/subscriptions', SUB, format='json').status_code, 201)
        fake = types.SimpleNamespace(webpush=mock.Mock(), WebPushException=FakeWebPushException)
        with mock.patch.dict(sys.modules, {'pywebpush': fake}):
            self.assertEqual(push.send(self.u, 'hello'), 1)
            fake.webpush.side_effect = FakeWebPushException(410)
            push.send(self.u, 'hello')
        self.assertFalse(PushSubscription.objects.exists())     # the browser dropped it
