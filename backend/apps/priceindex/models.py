"""BMG construction price index: a basket of key materials, priced every day from live seller offers.

Collection runs from day one (hidden); the public pages are behind the `feature_price_index` switch and show a city only
when at least `index_min_sellers` sellers price the item there, so no single seller's price is ever exposed."""
from django.db import models


class IndexItem(models.Model):
    """One basket position, e.g. "Cement M400, 50 kg bag". Products match by category, and optionally grade, unit and a
    word in the name, so the index compares like with like (a 50 kg bag is not a tonne)."""
    slug = models.SlugField(max_length=40, unique=True)
    name_uz = models.CharField(max_length=120)
    name_ru = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    category_slug = models.SlugField(max_length=60)
    grade = models.CharField(max_length=20, blank=True)       # Product.grade, case-insensitive; blank = any
    unit = models.CharField(max_length=20, blank=True)        # Product.unit; blank = any
    keyword = models.CharField(max_length=40, blank=True)     # must appear in the product name; blank = any
    active = models.BooleanField(default=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['position', 'id']

    def name(self, lang):
        from apps.core.lang import field, show
        return show(getattr(self, f'name_{field(lang)}', '') or self.name_ru, lang)


class PriceSnapshot(models.Model):
    """One item in one city on one day. Prices in UZS per the item's unit; one vote per seller (its lowest offer)."""
    item = models.ForeignKey(IndexItem, on_delete=models.CASCADE, related_name='snapshots')
    city = models.CharField(max_length=80, db_index=True)
    date = models.DateField(db_index=True)
    median = models.DecimalField(max_digits=16, decimal_places=2)
    p25 = models.DecimalField(max_digits=16, decimal_places=2)
    p75 = models.DecimalField(max_digits=16, decimal_places=2)
    low = models.DecimalField(max_digits=16, decimal_places=2)
    high = models.DecimalField(max_digits=16, decimal_places=2)
    sellers = models.PositiveIntegerField()        # sellers counted after outliers were dropped
    offers = models.PositiveIntegerField()         # live offers seen (before one-vote-per-seller)
    dropped = models.PositiveIntegerField(default=0)   # sellers dropped as outliers

    class Meta:
        unique_together = [('item', 'city', 'date')]
        indexes = [models.Index(fields=['item', 'city', '-date'])]


class SnapshotRun(models.Model):
    """One collection per day: the 5-minute timer runs it once, a manual run replaces that day's rows."""
    date = models.DateField(primary_key=True)
    rows = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now=True)
