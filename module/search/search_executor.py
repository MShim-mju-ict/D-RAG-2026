"""Execute an ES search and write results to xlsx + txt.

The xlsx (ID, Score, Source) is consumed by the grader; the txt (formatted
hit dump) is fed to the LLM reranker as context.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import elasticsearch
import pandas as pd

from module.connection.elasticsearch_client import get_es_client
from module.connection.retry import with_retry

logger = logging.getLogger(__name__)

_ES_TRANSIENT = (elasticsearch.ConnectionError, elasticsearch.ConnectionTimeout)


@with_retry(retryable=_ES_TRANSIENT)
def execute_and_save(
    index_name: str,
    query: dict[str, Any],
    output_name: str,
    save_dir: Path,
) -> list[dict]:
    """Run `query` against `index_name`, write xlsx+txt, return the hits list."""
    es = get_es_client()
    response = es.search(index=index_name, body=query)
    hits = response.get("hits", {}).get("hits", [])

    save_dir.mkdir(parents=True, exist_ok=True)
    _write_xlsx(hits, save_dir / f"{output_name}.xlsx")
    _write_txt(hits, save_dir / f"{output_name}.txt")
    logger.info("Saved %d hits for %s", len(hits), output_name)
    return hits


def _write_xlsx(hits: list[dict], path: Path) -> None:
    rows = [
        {
            "ID": hit.get("_id", "Unknown ID"),
            "Score": hit.get("_score", 0),
            "Source": json.dumps(hit.get("_source", {}), ensure_ascii=False),
        }
        for hit in hits
    ]
    df = pd.DataFrame(rows, columns=["ID", "Score", "Source"])
    df.to_excel(path, index=False)


def _write_txt(hits: list[dict], path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        if not hits:
            f.write("No results found for this query.")
            return
        for hit in hits:
            doc_id = hit.get("_id", "Unknown ID")
            score = hit.get("_score", 0)
            source = hit.get("_source", {})
            f.write(f"--- Document ID: {doc_id} (Score: {score}) ---\n")
            f.write(json.dumps(source, ensure_ascii=False, indent=2))
            f.write("\n\n")
