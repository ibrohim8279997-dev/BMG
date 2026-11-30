from django.core.management.base import BaseCommand

from apps.notify import actions, service
from apps.orders import lifecycle
from apps.orders.services import expire_unpaid


class Command(BaseCommand):
    help = ('Run every 5 minutes from cron: cancel unpaid orders, cancel+refund parts sellers did not accept in time, '
            'remind sellers about stale prices, retry undelivered Telegram messages, collect the daily price index.')

    def handle(self, *args, **options):
        self.stdout.write(f'unpaid expired: {expire_unpaid()}')
        self.stdout.write(f'unaccepted parts cancelled: {lifecycle.expire_unaccepted()}')
        self.stdout.write(f'stale-price reminders: {actions.remind_stale()}')
        self.stdout.write(f'messages sent: {service.retry_pending()}')
        from apps.priceindex.service import snapshot_if_due
        self.stdout.write(f'price index rows: {snapshot_if_due()}')
        from apps.prorab.service import settle_due
        self.stdout.write(f'prorab bonuses settled: {settle_due()}')
