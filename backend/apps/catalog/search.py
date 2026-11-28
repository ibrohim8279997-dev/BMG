"""Catalog search over Product.search_key: every query word (folded, synonyms applied) must match. When nothing
matches, each word is replaced by its closest catalog words (typos: "semnt", "gazablok", "armatra")."""
import difflib

from django.db.models import Q

from .text import words

VOCAB_LIMIT = 5000


def _all_words(qs):
    vocab = set()
    for key in qs.values_list('search_key', flat=True)[:VOCAB_LIMIT]:
        vocab.update(key.split())
    return vocab


def search(qs, query):
    tokens = [w for w in words(str(query)[:100]) if len(w) >= 2][:8]
    if not tokens:
        return qs
    exact = qs
    for w in tokens:
        exact = exact.filter(search_key__contains=w)
    if exact.exists():
        return exact
    vocab = _all_words(qs)
    fuzzy = qs
    for w in tokens:
        near = difflib.get_close_matches(w, vocab, n=5, cutoff=0.72)
        if not near:
            return qs.none()
        cond = Q()
        for n in near:
            cond |= Q(search_key__contains=n)
        fuzzy = fuzzy.filter(cond)
    return fuzzy
