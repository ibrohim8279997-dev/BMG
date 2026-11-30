"""Prorab (builder) partner programme, behind `feature_prorab` (decisions 2026-11-30: 1A, 2A, 3A).

A builder shares an estimate link; a client who orders from it is attributed to the builder for
`prorab_referral_days`. The builder earns a bonus out of BMG's own earnings on that order (never a hidden markup paid
by the client), credited `prorab_hold_days` after the order is completed, and withdraws it from a balance."""
from django.conf import settings
from django.db import models


class ProrabProfile(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        APPROVED = 'approved'
        BLOCKED = 'blocked'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='prorab')
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=80)
    about = models.TextField(blank=True, max_length=1000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    # bonus rate fixed when staff approve: the launch rate for the first `prorab_launch_slots` partners until
    # `prorab_launch_until`, the base rate after that date for everyone
    launch_partner = models.BooleanField(default=False)
    card_number = models.CharField(max_length=16, blank=True)     # payouts by bank transfer to this card
    card_holder = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)


class Referral(models.Model):
    """A client opened a builder's estimate and ordered from it. The newest live referral wins (last touch)."""
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='prorab_referrals')
    prorab = models.ForeignKey(ProrabProfile, on_delete=models.CASCADE, related_name='referrals')
    share = models.ForeignKey('calculator.EstimateShare', null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)


class Bonus(models.Model):
    """One order's bonus. Pending until the hold passes, then credited to the ledger, or void (refund, fraud check)."""
    order = models.OneToOneField('orders.Order', on_delete=models.PROTECT, related_name='prorab_bonus')
    prorab = models.ForeignKey(ProrabProfile, on_delete=models.PROTECT, related_name='bonuses')
    percent = models.DecimalField(max_digits=5, decimal_places=2)
    amount = models.DecimalField(max_digits=16, decimal_places=2, default=0)     # set when credited
    status = models.CharField(max_length=10, default='pending', db_index=True)    # pending / credited / void
    void_reason = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    credited_at = models.DateTimeField(null=True, blank=True)


class Ledger(models.Model):
    """The builder's balance: bonus (+), payout (-), payout_back (+, a rejected payout)."""
    prorab = models.ForeignKey(ProrabProfile, on_delete=models.PROTECT, related_name='ledger')
    kind = models.CharField(max_length=12)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    bonus = models.ForeignKey(Bonus, null=True, blank=True, on_delete=models.PROTECT)
    payout = models.ForeignKey('Payout', null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class Payout(models.Model):
    prorab = models.ForeignKey(ProrabProfile, on_delete=models.PROTECT, related_name='payouts')
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    card_number = models.CharField(max_length=16)
    card_holder = models.CharField(max_length=120)
    status = models.CharField(max_length=10, default='requested', db_index=True)   # requested / paid / rejected
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name='+')
