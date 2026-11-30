from django.urls import path

from . import push

urlpatterns = [
    path('push/key', push.PushKey.as_view()),
    path('push/subscriptions', push.Subscriptions.as_view()),
]
