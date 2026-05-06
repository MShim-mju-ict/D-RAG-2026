"""Build Elasticsearch bool queries from comma-and-newline-delimited keyword text.

Each non-empty input line is one row. Within a row, keywords are alternatives
(should/OR). Across rows, behavior depends on QueryType:
  - EXACT/NGRAM:   every row must match (must/AND)
  - HYBRID/HYBRID_NGRAM: 2-tiered — strict-all-rows boosted, loose-any-row baseline
N-gram variants use phrase matching instead of standard multi_match for
correct Korean tokenization.
"""
from __future__ import annotations

from typing import Any, Sequence

from config.run_config import QueryType

DEFAULT_FIELDS: tuple[str, ...] = ("name", "alternateName", "description", "keywords", "augmeta")
DEFAULT_SOURCE: tuple[str, ...] = ("name", "alternateName", "description", "keywords")
DEFAULT_SIZE: int = 10


def build_query(
    query_text: str,
    query_type: QueryType,
    target_fields: Sequence[str] | None = None,
    size: int | None = None,
) -> dict[str, Any]:
    """Build the ES query dict for `query_text` according to `query_type`."""
    fields = list(target_fields) if target_fields is not None else list(DEFAULT_FIELDS)
    sz = size if size is not None else DEFAULT_SIZE

    rows = _parse_rows(query_text)
    if not rows:
        return {"query": {"match_all": {}}}

    use_phrase = query_type in (QueryType.NGRAM, QueryType.HYBRID_NGRAM)
    tiered = query_type in (QueryType.HYBRID, QueryType.HYBRID_NGRAM)

    row_clauses = [_row_clause(row, fields, use_phrase) for row in rows]

    if tiered:
        all_should: list[dict[str, Any]] = []
        for row in rows:
            all_should.extend(_clauses(row, fields, use_phrase))
        body = {
            "bool": {
                "should": [
                    {"bool": {"must": row_clauses, "boost": 10.0}},
                    {"bool": {"should": all_should, "minimum_should_match": 1, "boost": 1.0}},
                ],
                "minimum_should_match": 1,
            }
        }
    else:
        body = {"bool": {"must": row_clauses}}

    return {"size": sz, "_source": list(DEFAULT_SOURCE), "query": body}


def _parse_rows(query_text: str) -> list[list[str]]:
    if not query_text:
        return []
    rows = []
    for line in query_text.strip().split("\n"):
        kws = [k.strip() for k in line.split(",") if k.strip()]
        if kws:
            rows.append(kws)
    return rows


def _clauses(keywords: Sequence[str], fields: Sequence[str], use_phrase: bool) -> list[dict]:
    clauses = []
    for kw in keywords:
        clause: dict[str, Any] = {"multi_match": {"query": kw, "fields": list(fields)}}
        # Phrase mode degrades to standard match for single-char tokens to avoid noise.
        if use_phrase and len(kw) >= 2:
            clause["multi_match"]["type"] = "phrase"
        clauses.append(clause)
    return clauses


def _row_clause(keywords: Sequence[str], fields: Sequence[str], use_phrase: bool) -> dict:
    return {
        "bool": {
            "should": _clauses(keywords, fields, use_phrase),
            "minimum_should_match": 1,
        }
    }
