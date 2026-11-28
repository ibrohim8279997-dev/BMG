"""Queue and deliver user messages. `notify()` writes an outbox row inside the caller's transaction and sends it after
commit, so a rolled-back change never produces a message. Delivery never raises into the business flow."""
import logging

from django.db import transaction
from django.utils import timezone

from .models import Notification
from .texts import BUTTONS, T, lang_of, pick

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 5


def chat_id_for(user):
    from apps.accounts.models import TelegramLink
    link = TelegramLink.objects.filter(phone=user.phone).first() if user.phone else None
    if link:
        return link.chat_id
    return user.telegram_id      # in a private chat the chat id equals the user id


def button(key, data, lang):
    return {'text': pick(BUTTONS, key, lang), 'callback_data': data}


def notify(user, kind, buttons=None, **ctx):
    """buttons: list of rows, each a list of (button_key, callback_data)."""
    if user is None:
        return None
    lang = lang_of(user)
    text = pick(T, kind, lang).format(**ctx)
    rows = [[button(k, d, lang) for k, d in row] for row in (buttons or [])]
    n = Notification.objects.create(user=user, kind=kind, text=text, buttons=rows)
    transaction.on_commit(lambda: deliver(n.pk))
    from . import push
    if push.enabled():
        transaction.on_commit(lambda: push.send(user, text))
    return n


def notify_ops(kind, text):
    """A task for the BMG operations Telegram group (setting ops_telegram_chat_id); skipped when not set."""
    from apps.core.models import Setting
    raw = str(Setting.get('ops_telegram_chat_id') or '').strip()
    if not raw.lstrip('-').isdigit():
        return None
    n = Notification.objects.create(chat_id=int(raw), kind=kind, text=text[:4000])
    transaction.on_commit(lambda: deliver(n.pk))
    return n


def deliver(pk):
    from apps.accounts import telegram
    n = Notification.objects.select_related('user').filter(pk=pk, status=Notification.Status.PENDING).first()
    if n is None:
        return None
    chat = n.chat_id or (chat_id_for(n.user) if n.user else None)
    if not chat:
        n.status = Notification.Status.SKIPPED
        n.save(update_fields=['status'])
        return n
    markup = {'inline_keyboard': n.buttons} if n.buttons else None
    try:
        r = telegram.send_message(chat, n.text, markup)
    except Exception:          # a message must never break the order flow
        log.exception('notification %s failed', pk)
        r = None
    n.attempts += 1
    if r and r.get('ok'):
        n.status, n.sent_at = Notification.Status.SENT, timezone.now()
    elif n.attempts >= MAX_ATTEMPTS:
        n.status = Notification.Status.FAILED
    n.save(update_fields=['status', 'attempts', 'sent_at'])
    return n


def retry_pending(limit=200):
    sent = 0
    for pk in Notification.objects.filter(status=Notification.Status.PENDING).order_by('id') \
            .values_list('pk', flat=True)[:limit]:
        n = deliver(pk)
        sent += bool(n and n.status == Notification.Status.SENT)
    return sent
