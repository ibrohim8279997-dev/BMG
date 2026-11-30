"""Public price index API (behind `feature_price_index`) and the seller's own position against the median."""
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.lang import clean as clean_lang
from apps.sellers.views import IsApprovedSeller

from . import service as s
from .models import IndexItem


def _city(request, available):
    city = request.query_params.get('city', '').strip()[:80]
    if city:
        return city
    return available[0] if available else 'Tashkent'


class Index(APIView):
    """All basket items for one city: latest median, 7- and 30-day change. ?category= narrows it (price pages)."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        if not s.on():
            return Response({'error': 'feature_off'}, status=404)
        lang = clean_lang(request.query_params.get('lang'))
        available = s.cities()
        city = _city(request, available)
        items = IndexItem.objects.filter(active=True)
        cat = request.query_params.get('category', '').strip()[:60]
        if cat:
            items = items.filter(category_slug=cat)
        rows = [s.item_summary(i, city, lang) for i in items]
        return Response({'city': city, 'cities': available, 'min_sellers': s.min_sellers(),
                         'items': [r for r in rows if r['now'] is not None]})


class IndexItemView(APIView):
    """One item: weekly series for the city (12 weeks) and the latest median in every published city."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug):
        if not s.on():
            return Response({'error': 'feature_off'}, status=404)
        item = get_object_or_404(IndexItem, slug=slug, active=True)
        lang = clean_lang(request.query_params.get('lang'))
        available = s.cities()
        city = _city(request, available)
        summary = s.item_summary(item, city, lang)
        table = [r for r in (s.item_summary(item, c, lang) for c in available) if r['now'] is not None]
        return Response({**summary, 'series': s.weekly_series(item, city), 'cities': table,
                         'min_sellers': s.min_sellers()})


class SellerPosition(APIView):
    permission_classes = [IsApprovedSeller]

    def get(self, request):
        if not s.on():
            return Response({'error': 'feature_off'}, status=404)
        return Response(s.position(request.user.seller, clean_lang(request.query_params.get('lang'))))
