"""Outbox of messages to users (Telegram). Written in the same transaction as the change it reports, sent after
commit; failed rows are retried by `manage.py order_timers`. Text is stored as sent, for support and audit."""
from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        SENT = 'sent'
        FAILED = 'failed'        # retries exhausted
        SKIPPED = 'skipped'      # the user has no Telegram chat linked

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name='notifications')
    chat_id = models.BigIntegerField(null=True, blank=True)   # a group chat (BMG operations) instead of a user
    kind = models.CharField(max_length=40)
    text = models.TextField()
    buttons = models.JSONField(default=list, blank=True)      # Telegram inline keyboard rows
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-id']


class PushSubscription(models.Model):
    """A browser that agreed to receive BMG push messages (Web Push, VAPID). Removed when the browser drops it."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='push_subscriptions')
    endpoint = models.URLField(max_length=500, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=60)
    created_at = models.DateTimeField(auto_now_add=True)
