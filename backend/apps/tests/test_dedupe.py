"""Duplicate cards: proposed by rules/AI, merged only by staff; offers move, a seller's fresher price wins."""
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.utils import timezone

from apps.catalog import dedupe
from apps.catalog.models import MergeSuggestion, Offer, Product

from .base import Base


class Dedupe(Base):
    def setUp(self):
        super().setUp()
        self.s1, self.s2 = self.seller(), self.seller()
        self.a = self.offer(self.s1, price=50000, name='Цемент М400 50кг')
        self.b = self.offer(self.s2, price=48000, name='50 kg sement M-400')
        self.other = self.offer(self.s1, price=30000, name='Цемент М400 25кг')     # different packaging
        self.staff = self.user('staff')

    def test_rules_find_same_product_not_different_size(self):
        made = dedupe.scan(use_ai=False)
        self.assertEqual(made['same_key'], 1)
        s = MergeSuggestion.objects.get()
        self.assertEqual({s.source_id, s.target_id}, {self.a.product_id, self.b.product_id})
        self.assertEqual(dedupe.scan(use_ai=False)['same_key'], 0)               # not proposed twice

    def test_merge_moves_offers_and_keeps_history(self):
        dedupe.scan(use_ai=False)
        s = MergeSuggestion.objects.get()
        dst, src_id = dedupe.merge(s.id, self.staff)
        self.assertEqual(Offer.objects.filter(product=dst).count(), 2)
        self.assertFalse(Product.objects.filter(pk=src_id).exists())
        s.refresh_from_db()
        self.assertEqual((s.status, s.source_id), ('merged', None))
        self.assertTrue(s.source_name)
        with self.assertRaises(ValueError):
            dedupe.merge(s.id, self.staff)

    def test_same_seller_on_both_cards_keeps_fresher_price(self):
        c = self.offer(self.s1, price=47000, name='Sement M400 50kg')    # s1 again, on the "b"-like card
        Offer.objects.filter(pk=self.a.pk).update(confirmed_at=timezone.now() - timedelta(days=2))
        MergeSuggestion.objects.create(source=c.product, source_name=c.product.name, target=self.a.product, reason='same_key')
        dedupe.merge(MergeSuggestion.objects.get(source=c.product).id, self.staff)
        mine = Offer.objects.get(product=self.a.product, seller=self.s1)
        self.assertEqual(mine.price, Decimal('47000'))

    def test_ai_only_asked_for_near_pairs_with_same_numbers(self):
        self.offer(self.s2, price=1, name='Цемент Кувасой М400 50кг')
        with mock.patch('apps.ai.service.complete', return_value='yes') as ask:
            made = dedupe.scan()
        self.assertGreaterEqual(made['ai'], 1)
        for call in ask.call_args_list:                                      # 25 kg never compared with 50 kg
            self.assertFalse('25' in call.args[1] and '50' in call.args[1])
