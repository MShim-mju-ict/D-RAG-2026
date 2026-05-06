"""Parse the rerank LLM's text output into a structured Excel.

The reranker emits lines like:  ID: 150123 Name: ... expl: ...
Each row's URL is enriched by looking up the source document in Elasticsearch.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

import elasticsearch
import pandas as pd

from config import settings
from module.connection.elasticsearch_client import get_es_client
from module.connection.retry import with_retry

logger = logging.getLogger(__name__)

_ROW_PATTERN = re.compile(
    r"ID:\s*(?P<id>\S+)\s+Name:\s*(?P<name>.+?)\s+expl:\s*(?P<expl>.+?)(?=\*\*|\n|$)",
    flags=re.IGNORECASE,
)

_ES_TRANSIENT = (elasticsearch.ConnectionError, elasticsearch.ConnectionTimeout)


@with_retry(retryable=_ES_TRANSIENT)
def _es_get(index_name: str, doc_id: str) -> dict:
    return get_es_client().get(index=index_name, id=doc_id)


def _get_url_by_id(index_name: str, doc_id: str) -> str:
    try:
        response = _es_get(index_name, doc_id)
        return response["_source"].get("url", "N/A")
    except Exception as e:
        logger.warning("URL lookup failed for ID %s: %s", doc_id, e)
        return "N/A"


def parse_result_to_excel(content: str, save_dir: Path, name: str) -> Path:
    """Parse `content` and write an Excel with columns ID, Name, URL, Explanation.

    Always writes a file (with headers only if no rows matched). Returns the path.
    """
    rows = []
    for match in _ROW_PATTERN.finditer(content):
        doc_id = match.group("id").strip()
        rows.append({
            "ID": doc_id,
            "Name": match.group("name").strip(),
            "URL": _get_url_by_id(settings.ES_INDEX_NAME, doc_id),
            "Explanation": match.group("expl").strip(),
        })

    save_dir.mkdir(parents=True, exist_ok=True)
    out_path = save_dir / f"{name}.xlsx"

    df = pd.DataFrame(rows, columns=["ID", "Name", "URL", "Explanation"])
    df.to_excel(out_path, index=False)
    logger.info("Saved %d entries to %s", len(rows), out_path)
    return out_path
