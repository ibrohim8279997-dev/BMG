"""Masters directory and labour estimate: off by default, median of verified masters' own prices, phone audited."""
from decimal import Decimal

from apps.audit.models import AuditLog
from apps.core.models import Setting
from apps.masters.labour import estimate
from apps.masters.models import Master, MasterPrice

from .base import Base


class Masters(Base):
    def setUp(self):
        super().setUp()
        for i, price in enumerate((30000, 40000, 90000)):
            m = Master.objects.create(name=f'Usta {i}', phone=f'+99890000000{i}', city='Tashkent', verified=True)
            MasterPrice.objects.create(master=m, work='plaster', price=price)
        hidden = Master.objects.create(name='Unverified', phone='+998900000009', city='Tashkent', verified=False)
        MasterPrice.objects.create(master=hidden, work='plaster', price=1)

    def test_off_by_default(self):
        self.assertEqual(self.api.get('/api/v1/masters').status_code, 404)

    def test_list_hides_phone_and_reveal_is_audited(self):
        Setting.objects.create(key='feature_masters', value=True)
        rows = self.api.get('/api/v1/masters', {'city': 'tashkent', 'work': 'plaster'}).json()
        self.assertEqual(len(rows), 4)
        self.assertNotIn('phone', rows[0])
        self.assertEqual(self.api.post(f"/api/v1/masters/{rows[0]['id']}/phone").status_code, 403)   # guests
        self.login(self.user())
        self.assertTrue(self.api.post(f"/api/v1/masters/{rows[0]['id']}/phone").json()['phone'].startswith('+998'))
        self.assertTrue(AuditLog.objects.filter(action='master_phone_revealed').exists())

    def test_labour_uses_median_of_verified_only(self):
        lab = estimate([{'key': 'wall_plaster', 'basis_area': '100', 'need': '900'}], 'Tashkent')
        line = lab['lines'][0]
        self.assertEqual((line['work'], line['price'], line['sum'], line['masters']), ('plaster', '40000', '4000000', 3))

    def test_estimate_contains_labour_when_on(self):
        Setting.objects.create(key='feature_masters', value=True)
        self.offer(self.seller(), cat='plaster', name='Plaster 30kg', stock=10 ** 6)
        r = self.api.post('/api/v1/calculate/preview', dict(type='apartment', area=60, floors=1, rooms=2, city='Tashkent',
                                                            zones=['walls']), format='json').json()
        self.assertGreater(Decimal(r['labour']['total']), 0)
