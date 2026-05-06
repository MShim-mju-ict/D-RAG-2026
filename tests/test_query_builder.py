"""Tests for module.search.query_builder.build_query — structural shape per QueryType."""
from __future__ import annotations

import pytest

from config.run_config import QueryType
from module.search.query_builder import build_query


SAMPLE = "학교, 학원, 교육기관\n급식, 식사, 식단"


def test_empty_input_returns_match_all():
    assert build_query("", QueryType.HYBRID) == {"query": {"match_all": {}}}


@pytest.mark.parametrize("qt", [QueryType.EXACT, QueryType.NGRAM])
def test_strict_uses_must(qt):
    q = build_query(SAMPLE, qt)
    top = q["query"]["bool"]
    assert "must" in top and "should" not in top
    assert len(top["must"]) == 2  # one per row


@pytest.mark.parametrize("qt", [QueryType.HYBRID, QueryType.HYBRID_NGRAM])
def test_hybrid_is_two_tier(qt):
    q = build_query(SAMPLE, qt)
    should = q["query"]["bool"]["should"]
    assert len(should) == 2
    assert should[0]["bool"]["boost"] == 10.0
    assert should[1]["bool"]["boost"] == 1.0


def test_ngram_uses_phrase_match():
    q = build_query(SAMPLE, QueryType.NGRAM)
    first = q["query"]["bool"]["must"][0]["bool"]["should"][0]["multi_match"]
    assert first.get("type") == "phrase"


def test_exact_does_not_use_phrase():
    q = build_query(SAMPLE, QueryType.EXACT)
    first = q["query"]["bool"]["must"][0]["bool"]["should"][0]["multi_match"]
    assert "type" not in first


def test_short_keyword_skips_phrase_in_ngram():
    """Single-char keywords degrade to standard match even in ngram mode."""
    q = build_query("a, bb", QueryType.NGRAM)
    clauses = q["query"]["bool"]["must"][0]["bool"]["should"]
    assert "type" not in clauses[0]["multi_match"]   # 'a' (1 char) → no phrase
    assert clauses[1]["multi_match"]["type"] == "phrase"  # 'bb' (2 chars) → phrase


def test_default_size_and_source():
    q = build_query(SAMPLE, QueryType.HYBRID)
    assert q["size"] == 10
    assert "_source" in q
