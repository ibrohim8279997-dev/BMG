"""Masters (ustalar): tradespeople who set their own prices per work type. BMG staff add and verify them; the
estimate shows the median price of verified masters in the city as an approximate labour cost."""
from django.db import models

WORKS = ('masonry', 'plaster', 'screed', 'tile', 'paint', 'drywall', 'roofing', 'concrete', 'windows', 'doors')
WORK_UNIT = {'concrete': 'm3', 'doors': 'pcs'}            # everything else per m2


class Master(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)                # hidden; revealed on request, audited
    city = models.CharField(max_length=80, db_index=True)
    about = models.TextField(blank=True, max_length=1000)
    verified = models.BooleanField(default=False)          # BMG checked identity / works
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class MasterPrice(models.Model):
    master = models.ForeignKey(Master, on_delete=models.CASCADE, related_name='prices')
    work = models.CharField(max_length=12)
    price = models.DecimalField(max_digits=12, decimal_places=2)   # UZS per WORK_UNIT

    class Meta:
        unique_together = [('master', 'work')]
