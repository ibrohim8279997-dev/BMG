"""Superadmin: platform settings (fees, deadlines, courier, frozen-feature switches)."""
from rest_framework.response import Response

from apps.audit.models import log as audit
from apps.core.models import Setting

from .views import AdminBase


SETTING_TYPES = {'prepayment_percent': (int, float), 'prepayment_min_order_sum': (int, float),
                 'prepayment_cash_percent': (int, float), 'cash_commission_percent': (int, float), 'seller_identity_check': (bool,),
                 'large_object_area': (int, float),
                 'bypass_check_days': (int,), 'order_payment_ttl_minutes': (int,), 'max_open_unpaid_orders': (int,),
                 'delivery_cost_max': (int, float), 'ai_daily_calls_per_user': (int,), 'ai_daily_calls_total': (int,),
                 'phone_reveals_per_day': (int,), 'support_phone': (str,), 'support_telegram': (str,), 'support_email': (str,),
                 'prepayment_first_order_free': (bool,), 'seller_accept_minutes': (int,), 'work_hour_start': (int,),
                 'work_hour_end': (int,), 'offer_stale_remind_days': (int,), 'offer_stale_hide_days': (int,),
                 'feature_finance_model': (bool,), 'feature_crm': (bool,), 'feature_3d_interior': (bool,),
                 'feature_complex_object': (bool,), 'bmg_courier_max_kg': (int, float), 'bmg_courier_price': (int, float),
                 'bmg_courier_cities': (str,), 'ops_telegram_chat_id': (str,),
                 'feature_installments': (bool,), 'installment_provider': (str,), 'feature_masters': (bool,),
                 'feature_web_push': (bool,), 'feature_price_index': (bool,), 'index_min_sellers': (int,),
                 'feature_prorab': (bool,), 'prorab_bonus_percent': (int, float), 'prorab_launch_bonus_percent': (int, float),
                 'prorab_launch_until': (str,), 'prorab_launch_slots': (int,), 'prorab_hold_days': (int,),
                 'prorab_referral_days': (int,), 'prorab_payout_min': (int, float), 'prorab_tariff_fee_percent': (int, float),
                 'prorab_tariff_min_orders': (int,)}


class Settings(AdminBase):
    required_perm = 'settings'

    def get(self, request):
        return Response({k: Setting.get(k) for k in SETTING_TYPES})

    def put(self, request):
        for k, v in request.data.items():
            types = SETTING_TYPES.get(k)
            if not types or not isinstance(v, types) or (types != (bool,) and isinstance(v, bool)):
                return Response({'error': 'invalid_request', 'field': k}, status=400)
            if types == (str,):
                if len(v) > 100:
                    return Response({'error': 'invalid_request', 'field': k}, status=400)
            elif types != (bool,) and not 0 <= v <= (100 if 'percent' in k or k == 'vat_rate' else 10**12):
                return Response({'error': 'invalid_request', 'field': k}, status=400)
        h0 = request.data.get('work_hour_start', Setting.get('work_hour_start'))
        h1 = request.data.get('work_hour_end', Setting.get('work_hour_end'))
        if not 0 <= h0 < h1 <= 24:          # the acceptance deadline walks working hours: an empty day would never end
            return Response({'error': 'invalid_request', 'field': 'work_hour_end'}, status=400)
        before = {k: Setting.get(k) for k in request.data}
        for k, v in request.data.items():
            Setting.objects.update_or_create(key=k, defaults={'value': v})
        changed = [k for k in request.data if before[k] != request.data[k]]
        audit(request, 'settings_changed', fields=list(request.data.keys()),
              before={k: before[k] for k in changed}, after={k: request.data[k] for k in changed})
        return Response({k: Setting.get(k) for k in SETTING_TYPES})
