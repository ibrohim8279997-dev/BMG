"""Staff: the price index basket, a manual collection run, and the weekly Telegram post (staff review and publish it;
BMG never posts by itself)."""
from decimal import Decimal

from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response

from apps.audit.models import log as audit
from apps.priceindex import service as s
from apps.priceindex.models import IndexItem, PriceSnapshot, SnapshotRun

from .views import AdminBase

FIELDS = ('slug', 'name_uz', 'name_ru', 'name_en', 'category_slug', 'grade', 'unit', 'keyword')
LIMITS = {'slug': 40, 'name_uz': 120, 'name_ru': 120, 'name_en': 120, 'category_slug': 60, 'grade': 20, 'unit': 20,
          'keyword': 40}


def payload(i):
    last = i.snapshots.order_by('-date').first()
    return {'id': i.id, **{f: getattr(i, f) for f in FIELDS}, 'active': i.active, 'position': i.position,
            'products': s.products_for(i).count(),
            'last': {'date': last.date.isoformat(), 'city': last.city, 'median': str(last.median),
                     'sellers': last.sellers} if last else None}


def clean(d):
    out = {}
    for f in FIELDS:
        v = str(d.get(f) or '').strip()
        if len(v) > LIMITS[f]:
            return None
        out[f] = v
    if not (out['slug'] and out['name_ru'] and out['category_slug']) or not out['slug'].replace('-', '').isalnum():
        return None
    out['active'] = d.get('active') is not False
    try:
        out['position'] = max(0, min(999, int(d.get('position') or 0)))
    except (TypeError, ValueError):
        return None
    return out


class Items(AdminBase):
    required_perm = 'catalog'

    def get(self, request):
        last = SnapshotRun.objects.order_by('-date').first()
        return Response({'items': [payload(i) for i in IndexItem.objects.all()],
                         'last_run': {'date': last.date.isoformat(), 'rows': last.rows} if last else None,
                         'public': s.on(), 'min_sellers': s.min_sellers()})

    def post(self, request):
        f = clean(request.data if isinstance(request.data, dict) else {})
        if f is None or IndexItem.objects.filter(slug=f['slug']).exists():
            return Response({'error': 'invalid_request'}, status=400)
        i = IndexItem.objects.create(**f)
        audit(request, 'index_item_created', object_type='index_item', object_id=i.id)
        return Response(payload(i), status=201)


class ItemDetail(AdminBase):
    required_perm = 'catalog'

    def put(self, request, pk):
        i = get_object_or_404(IndexItem, pk=pk)
        f = clean(request.data if isinstance(request.data, dict) else {})
        if f is None or IndexItem.objects.filter(slug=f['slug']).exclude(pk=pk).exists():
            return Response({'error': 'invalid_request'}, status=400)
        for k, v in f.items():
            setattr(i, k, v)
        i.save()
        audit(request, 'index_item_updated', object_type='index_item', object_id=i.id)
        return Response(payload(i))


class Run(AdminBase):
    required_perm = 'catalog'

    def post(self, request):
        rows = s.snapshot()
        audit(request, 'index_snapshot_run', rows=rows)
        return Response({'rows': rows, 'date': timezone.localdate().isoformat()})


ARROW = lambda c: '🔺' if c > 0 else ('🔻' if c < 0 else '▪️')   # noqa: E731

HEAD = {'uz': '📊 BMG qurilish narx indeksi — {city}, {date}\n(o‘rtacha narx, hafta davomida o‘zgarish)',
        'ru': '📊 Индекс цен BMG на стройматериалы — {city}, {date}\n(медианная цена, изменение за неделю)'}
FOOT = {'uz': '\nNarxlar BMG’dagi kamida {n} sotuvchining haqiqiy takliflaridan. Batafsil: {url}',
        'ru': '\nЦены — по реальным предложениям не менее {n} продавцов на BMG. Подробнее: {url}'}


class WeeklyPost(AdminBase):
    """Ready text for the Telegram channel in Uzbek and Russian; staff check the numbers and post it themselves."""
    required_perm = 'catalog'

    def get(self, request):
        from django.conf import settings
        city = request.query_params.get('city', '').strip()[:80] or (s.cities() or ['Tashkent'])[0]
        day = PriceSnapshot.objects.filter(city__iexact=city).aggregate(d=Max('date'))['d']
        out = {}
        for lang in ('uz', 'ru'):
            lines = [HEAD[lang].format(city=city, date=day.strftime('%d.%m.%Y') if day else '—')]
            for item in IndexItem.objects.filter(active=True):
                row = s.item_summary(item, city, lang)
                if row['now'] is None:
                    continue
                ch = Decimal(row['change_7d']) if row['change_7d'] is not None else None
                price = f'{int(Decimal(row["now"]["median"])):,}'.replace(',', ' ')
                tail = f' {ARROW(ch)} {ch:+}%' if ch is not None else ''
                lines.append(f'• {row["name"]}: {price} so‘m/{item.unit or "dona"}{tail}' if lang == 'uz' else
                             f'• {row["name"]}: {price} сум/{item.unit or "шт"}{tail}')
            url = f'{settings.SITE_URL.rstrip("/")}/{lang}/index?city={city}'
            lines.append(FOOT[lang].format(n=s.min_sellers(), url=url))
            out[lang] = '\n'.join(lines)
        return Response({'city': city, 'date': day.isoformat() if day else None, 'text': out})
