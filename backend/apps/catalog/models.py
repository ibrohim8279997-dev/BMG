import re
from datetime import timedelta

from django.db import models
from django.utils import timezone


class Category(models.Model):
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='children')
    name_uz = models.CharField(max_length=120)
    name_ru = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    # AI-generated, then human-reviewed (only reviewed text is shown publicly)
    description_uz = models.TextField(blank=True)
    description_ru = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    description_reviewed = models.BooleanField(default=False)

    def name(self, lang):
        if lang == 'oz':                     # Uzbek Cyrillic: generated from the Latin text
            from .text import uz_to_cyrillic
            return uz_to_cyrillic(self.name_uz)
        return getattr(self, f'name_{lang}', self.name_ru)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        for p in self.products.all():        # names of the category are part of every product's search key
            p.refresh_search_key()

    def description(self, lang):
        if not self.description_reviewed:
            return ''
        if lang == 'oz':
            from .text import uz_to_cyrillic
            return uz_to_cyrillic(self.description_uz)
        return getattr(self, f'description_{lang}', '')


def name_key(name: str) -> str:
    return re.sub(r'\s+', ' ', name.strip().lower())[:200]


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name = models.CharField(max_length=200)
    name_key = models.CharField(max_length=200)
    unit = models.CharField(max_length=20, blank=True)
    # photo found by AI web search, downloaded, validated and stored privately; served via /products/<id>/image
    image = models.CharField(max_length=80, blank=True)
    image_status = models.CharField(max_length=10, blank=True)   # '' not searched / found / not_found
    brand = models.CharField(max_length=60, blank=True)
    grade = models.CharField(max_length=20, blank=True)           # M400, D500, B25 ... (from the name or the price list)
    weight_kg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)   # per one unit sold
    description = models.TextField(blank=True, max_length=3000)
    # folded Latin form of name/brand/grade/category in all languages (catalog.text): one search for every spelling
    search_key = models.CharField(max_length=500, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def refresh_search_key(self, save=True):
        from .text import search_key
        c = self.category
        self.search_key = search_key(self.name, self.brand, self.grade, c.name_uz, c.name_ru, c.name_en, c.slug)
        if save:
            Product.objects.filter(pk=self.pk).update(search_key=self.search_key)

    def save(self, *args, **kwargs):
        from decimal import Decimal
        from .text import grade_from_name, weight_from_name
        if not self.grade:
            self.grade = grade_from_name(self.name)
        if self.weight_kg is None:
            w = weight_from_name(self.name)
            self.weight_kg = Decimal(str(w)) if w else None
        self.refresh_search_key(save=False)
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'search_key', 'grade', 'weight_kg'}
        super().save(*args, **kwargs)

    class Meta:
        unique_together = [('category', 'name_key')]


class Offer(models.Model):
    """Price and stock come ONLY from sellers; the platform never sets prices."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='offers')
    seller = models.ForeignKey('sellers.Seller', on_delete=models.CASCADE, related_name='offers')
    price = models.DecimalField(max_digits=14, decimal_places=2)
    stock = models.DecimalField(max_digits=12, decimal_places=3)
    cost_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    # last time the seller set or confirmed price and stock (edit, import, Telegram "unchanged"); stale offers hide
    confirmed_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        unique_together = [('product', 'seller')]


def live_offers():
    """Offers a client may see and order: active, in stock, approved seller, price confirmed recently."""
    from apps.core.models import Setting
    qs = Offer.objects.filter(active=True, stock__gt=0, seller__status='approved')
    days = int(Setting.get('offer_stale_hide_days') or 0)
    if days > 0:
        qs = qs.filter(confirmed_at__gte=timezone.now() - timedelta(days=days))
    return qs


def is_live(offer):
    return live_offers().filter(pk=offer.pk).exists()


class PriceImport(models.Model):
    # null only while staff imports a seller's file and the seller is not determined yet
    seller = models.ForeignKey('sellers.Seller', null=True, blank=True, on_delete=models.CASCADE, related_name='imports')
    created_by = models.ForeignKey('accounts.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    file_name = models.CharField(max_length=200, blank=True)
    stored_name = models.CharField(max_length=80)
    header_row = models.PositiveIntegerField(default=0)   # rows above it (title, company, INN) are not goods
    headers = models.JSONField(default=list)
    ai = models.JSONField(default=dict, blank=True)       # what AI determined: mapped fields, seller detection
    mapping = models.JSONField(default=dict)        # field -> column index
    status = models.CharField(max_length=10, default='draft')   # draft / confirmed
    result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class MergeSuggestion(models.Model):
    """"These two products are the same": proposed by rules (same folded name) or by AI, decided by staff.
    Merging moves the source's offers onto the target, so sellers' prices become comparable on one card."""
    class Status(models.TextChoices):
        NEW = 'new'
        MERGED = 'merged'
        REJECTED = 'rejected'

    source = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL, related_name='+')   # gone once merged
    source_name = models.CharField(max_length=200)
    target = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='+')
    reason = models.CharField(max_length=10)                 # same_key | ai
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW, db_index=True)
    decided_by = models.ForeignKey('accounts.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('source', 'target')]
