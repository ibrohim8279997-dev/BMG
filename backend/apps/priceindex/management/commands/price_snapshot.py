from datetime import date

from django.core.management.base import BaseCommand

from apps.priceindex.service import snapshot


class Command(BaseCommand):
    help = 'Collect the price index for today (or --date YYYY-MM-DD). The 5-minute order timer already runs it daily.'

    def add_arguments(self, parser):
        parser.add_argument('--date', default='')

    def handle(self, *args, **options):
        day = date.fromisoformat(options['date']) if options['date'] else None
        self.stdout.write(f'price index rows: {snapshot(day)}')
