"""Superadmin: duplicate product cards. Rules and AI propose, a person merges or rejects."""
from rest_framework.response import Response

from apps.audit.models import log as audit
from apps.catalog import dedupe
from apps.catalog.models import MergeSuggestion

from .views import AdminBase


def card(p):
    return {'id': p.id, 'name': p.name, 'category': p.category.slug, 'offers': p.offers.count(), 'brand': p.brand,
            'grade': p.grade, 'weight_kg': str(p.weight_kg) if p.weight_kg is not None else None}


class Duplicates(AdminBase):
    required_perm = 'catalog'

    def get(self, request):
        qs = MergeSuggestion.objects.filter(status='new').select_related('source__category', 'target__category')
        return Response([{'id': s.id, 'reason': s.reason, 'source': card(s.source), 'target': card(s.target)}
                         for s in qs.order_by('reason', 'id')[:200] if s.source_id])


class DuplicateScan(AdminBase):
    required_perm = 'catalog'

    def post(self, request):
        made = dedupe.scan(user=request.user, use_ai=request.data.get('ai') is not False)
        audit(request, 'duplicates_scanned', **made)
        return Response(made)


class DuplicateDecide(AdminBase):
    required_perm = 'catalog'

    def post(self, request, pk):
        action = request.data.get('action')
        if not MergeSuggestion.objects.filter(pk=pk).exists():
            return Response(status=404)
        try:
            if action == 'merge':
                dst, src_id = dedupe.merge(pk, request.user)
                audit(request, 'products_merged', object_type='product', object_id=dst.id, merged=src_id)
            elif action == 'reject':
                dedupe.reject(pk, request.user)
            else:
                return Response({'error': 'invalid_request'}, status=400)
        except ValueError:
            return Response({'error': 'invalid_state'}, status=400)
        return Response({'ok': True})
