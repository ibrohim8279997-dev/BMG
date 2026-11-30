from django.db import models


class Setting(models.Model):
    """Superadmin-editable switches/values (e.g. prepayment, min order threshold)."""
    key = models.CharField(max_length=80, primary_key=True)
    value = models.JSONField()
    updated_at = models.DateTimeField(auto_now=True)

    DEFAULTS = {
        'prepayment_percent': 2,            # % of order, kept by BMG (buyer panel: 1-3% acceptable, 5% was a stop factor)
        'prepayment_min_order_sum': 0,      # below this -> no prepayment (UZS)
        'prepayment_cash_percent': 2,       # prepayment when rest is paid in cash
        'prepayment_first_order_free': True,  # a client's first order carries no service fee
        'cash_commission_percent': 0,       # commission on goods in cash orders; seller owes it, netted from payouts
        'seller_identity_check': False,     # off by default
        'default_commission_percent': 3,    # BMG agent fee, % of the deal; a seller may have its own rate
        'order_payment_ttl_minutes': 60,    # unpaid orders are cancelled after this and their stock returns (0 = never)
        'seller_accept_minutes': 120,       # working minutes a seller has to accept a paid order (0 = no deadline)
        'work_hour_start': 9,               # Tashkent working hours for that deadline
        'work_hour_end': 19,
        'offer_stale_remind_days': 5,       # seller is asked in Telegram to confirm prices not updated this long
        'offer_stale_hide_days': 7,         # offers not confirmed this long are hidden from the site (0 = never)
        'bmg_courier_max_kg': 30,           # a seller's part up to this weight is delivered by the BMG courier (0 = off)
        'bmg_courier_price': 30000,         # UZS per pickup (one seller's part), paid online, kept by BMG
        'bmg_courier_cities': 'Tashkent',   # comma-separated cities the BMG courier serves
        'ops_telegram_chat_id': '',         # BMG operations Telegram group: courier tasks
        'max_open_unpaid_orders': 3,        # per client; blocks reserving a seller's whole stock with unpaid orders
        'delivery_cost_max': 5000000,       # UZS per delivery rule: delivery is not commissioned, so it is capped
        'ai_daily_calls_per_user': 300,     # AI calls per user per day (0 = no cap); staff are not capped
        'ai_daily_calls_total': 20000,      # AI calls per day for the whole platform (0 = no cap)
        'phone_reveals_per_day': 20,        # seller phone reveals per client per day
        'large_object_area': 1000,          # m2: individual terms for big objects
        'bypass_check_days': 3,             # phone revealed + order still open after N days -> flagged
        'vat_rate': 12,                     # standard VAT rate in Uzbekistan, %
        'bmg_vat_payer': False,             # off: commission without VAT; on: VAT is added on top of the commission
        'bmg_vat_from': '',                 # YYYY-MM-DD: VAT applies to deals created on/after this date
        'brv_value': 412000,                # base calculation value (BRV), UZS; update when the government changes it
        'vat_threshold_brv': 12000,         # general VAT regime threshold from 2026-06-01, in BRV
        'bmg_name': '',                     # BMG requisites printed on documents
        'bmg_inn': '',
        'bmg_address': '',
        'bmg_bank_name': '',
        'bmg_bank_account': '',
        'bmg_bank_mfo': '',
        # frozen until there is traction (2026-11-28): code stays, a superadmin switch turns each back on
        'feature_finance_model': False,     # superadmin financial model
        'feature_crm': False,               # sending order events to the CRM (events are still recorded)
        'feature_3d_interior': False,       # 3D house: generated interior and walk-through view
        'feature_complex_object': False,    # calculator object type "residential complex"
        # P2, ready behind switches until partners sign
        'feature_installments': False,      # pay an order in installments through a licensed operator
        'installment_provider': '',         # uzum_nasiya | alif | anor | test
        'feature_masters': False,           # masters (ustalar) directory and labour prices in the estimate
        'feature_web_push': False,          # browser push notifications (needs VAPID keys)
        # growth (2026-11-30): price index collects from day one; its public pages wait for this switch
        'feature_price_index': False,       # public BMG price index pages and the seller's position against the median
        'index_min_sellers': 3,             # a city is shown for an item only with at least this many sellers
        # prorab programme (decisions 1A, 2A, 3A): builders bring clients through estimate links and earn a bonus
        'feature_prorab': False,
        'prorab_bonus_percent': 1,          # % of delivered goods, paid out of BMG's own earnings on the order
        'prorab_launch_bonus_percent': 2,   # launch partners' rate until prorab_launch_until
        'prorab_launch_until': '2027-04-30',
        'prorab_launch_slots': 10,          # how many first approved builders get the launch rate
        'prorab_hold_days': 14,             # bonus is credited this long after the order is completed (refund window)
        'prorab_referral_days': 60,         # a client stays attributed to the builder this long after the link
        'prorab_payout_min': 100000,        # UZS
        'prorab_tariff_fee_percent': 1,     # service fee on a builder's own orders once he is an active builder
        'prorab_tariff_min_orders': 3,      # completed own orders in 30 days to get the prorab tariff
        'einvoice_api_enabled': False,      # direct e-invoice operator API: a stub until an operator is chosen
        'support_phone': '',                # BMG complaint contacts shown on seller profiles and footer
        'support_telegram': '',
        'support_email': '',
    }

    @classmethod
    def get(cls, key):
        row = cls.objects.filter(key=key).first()
        return row.value if row else cls.DEFAULTS[key]


class LegalDocument(models.Model):
    """Policies/terms, 3 languages, versioned. Edited by superadmin."""
    slug = models.SlugField(max_length=40)              # privacy, terms, seller-terms
    version = models.PositiveIntegerField(default=1)
    title_uz = models.CharField(max_length=200)
    title_ru = models.CharField(max_length=200)
    title_en = models.CharField(max_length=200)
    body_uz = models.TextField()
    body_ru = models.TextField()
    body_en = models.TextField()
    effective_from = models.DateField()

    class Meta:
        unique_together = [('slug', 'version')]
        ordering = ['slug', '-version']


class Event(models.Model):
    """Funnel step (calculator -> result -> cart -> order -> paid). No IP, no phone: an actor is a hashed random
    browser id or the user id. Client steps come from the browser; order steps are written by the server."""
    STEPS = ('calc_started', 'calc_done', 'add_to_cart', 'checkout_open', 'order_created', 'order_paid')
    name = models.CharField(max_length=20, db_index=True)
    actor = models.CharField(max_length=64, db_index=True)       # sha256(browser id) or "u<user id>"
    user = models.ForeignKey('accounts.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    props = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


def track(name, user=None, actor='', **props):
    if name not in Event.STEPS:
        return None
    if user is not None and not actor:
        actor = f'u{user.pk}'
    return Event.objects.create(name=name, user=user, actor=actor[:64] or 'unknown',
                                props={k: v for k, v in list(props.items())[:5]})
