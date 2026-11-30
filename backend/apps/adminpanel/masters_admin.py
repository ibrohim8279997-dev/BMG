"""Superadmin: masters (ustalar) and their prices."""
from django.shortcuts import get_object_or_404
from rest_framework.response import Response

from apps.audit.models import log as audit
from apps.masters.models import Master
from apps.masters.views import clean, save_master, staff_payload

from .views import AdminBase


class Masters(AdminBase):
    required_perm = 'sellers'

    def get(self, request):
        return Response([staff_payload(m) for m in Master.objects.prefetch_related('prices').order_by('-id')[:500]])

    def post(self, request):
        fields, prices, err = clean(request.data if isinstance(request.data, dict) else {})
        if err:
            return Response({'error': err}, status=400)
        m = save_master(Master(), fields, prices)
        audit(request, 'master_created', object_type='master', object_id=m.id)
        return Response(staff_payload(m), status=201)


class MasterDetail(AdminBase):
    required_perm = 'sellers'

    def put(self, request, pk):
        m = get_object_or_404(Master, pk=pk)
        fields, prices, err = clean(request.data if isinstance(request.data, dict) else {})
        if err:
            return Response({'error': err}, status=400)
        save_master(m, fields, prices)
        audit(request, 'master_updated', object_type='master', object_id=m.id)
        return Response(staff_payload(m))
