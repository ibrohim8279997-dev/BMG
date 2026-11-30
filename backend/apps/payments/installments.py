"""Installment (rassrochka) operators behind one interface. Off until a superadmin turns on feature_installments and
picks a provider whose contract and API keys exist. Real operators (Uzum Nasiya, Alif, Anor...) are stubs: their API
is implemented once a contract gives BMG the specification. The 'test' provider exists for staging and tests only."""
import hashlib
import hmac
import json

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import InstallmentApplication

MONTHS = (3, 6, 9, 12)          # the law allows at most 12 months from 2027-01-01


class ProviderError(Exception):
    pass


class Provider:
    name = ''

    def configured(self):
        return False

    def start(self, app, return_url):
        """Register the application with the operator; return the URL the client is sent to."""
        raise NotImplementedError

    def parse_callback(self, body: bytes, headers) -> tuple[str, str]:
        """Verify the operator's signature; return (external_id or 'bmg:<app id>', 'approved'|'declined')."""
        raise NotImplementedError


class TestProvider(Provider):
    """Signed with INSTALLMENT_TEST_SECRET; never configured in production unless that secret is set on purpose."""
    name = 'test'

    def configured(self):
        return bool(getattr(settings, 'INSTALLMENT_TEST_SECRET', ''))

    def start(self, app, return_url):
        return f'{return_url}?installment=test&app={app.pk}'

    def parse_callback(self, body, headers):
        secret = settings.INSTALLMENT_TEST_SECRET.encode()
        want = hmac.new(secret, body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(want, headers.get('X-Signature', '')):
            raise ProviderError('bad_signature')
        d = json.loads(body)
        return f"bmg:{int(d['application'])}", ('approved' if d.get('approved') is True else 'declined')


class ContractPending(Provider):
    """A real operator: wired in once the contract and API specification are signed."""
    def __init__(self, name):
        self.name = name


PROVIDERS = {p.name: p for p in (TestProvider(), ContractPending('uzum_nasiya'), ContractPending('alif'),
                                 ContractPending('anor'))}


def active_provider():
    from apps.core.models import Setting
    if not Setting.get('feature_installments'):
        return None
    p = PROVIDERS.get(str(Setting.get('installment_provider') or ''))
    return p if p and p.configured() else None


@transaction.atomic
def apply(order, months, return_url):
    p = active_provider()
    if p is None:
        raise ProviderError('installments_off')
    if months not in MONTHS or order.status != 'pending_payment' or order.payment_mode != 'full':
        raise ProviderError('invalid_request')
    app, _ = InstallmentApplication.objects.select_for_update().get_or_create(
        order=order, defaults={'provider': p.name, 'months': months})
    if app.status != 'created':
        raise ProviderError('invalid_state')
    app.months, app.provider = months, p.name
    app.save(update_fields=['months', 'provider'])
    return p.start(app, return_url)


@transaction.atomic
def callback(provider_name, body, headers):
    from apps.orders import services as osvc
    p = PROVIDERS.get(provider_name)
    if p is None or not p.configured():
        raise ProviderError('unknown_provider')
    ref, status = p.parse_callback(body, headers)
    q = InstallmentApplication.objects.select_for_update()
    app = q.filter(pk=int(ref[4:])).first() if ref.startswith('bmg:') else q.filter(external_id=ref).first()
    if app is None or app.provider != p.name:
        raise ProviderError('unknown_application')
    if app.status != 'created':
        return app                                   # repeated callback: already decided
    app.status, app.decided_at = status, timezone.now()
    app.raw = {'status': status}
    app.save(update_fields=['status', 'decided_at', 'raw'])
    if status == 'approved':
        osvc.mark_paid_external(app.order_id, 'installment')
    return app
