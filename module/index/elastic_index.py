"""Elasticsearch index lifecycle: create / recreate / index a document.

Network operations are retry-wrapped against transient connection errors;
data-shape errors (bad doc, schema mismatch) propagate immediately.
"""
from __future__ import annotations

import logging
from typing import Any

import elasticsearch

from module.connection.elasticsearch_client import get_es_client
from module.connection.retry import with_retry

logger = logging.getLogger(__name__)

_ES_TRANSIENT = (elasticsearch.ConnectionError, elasticsearch.ConnectionTimeout)


@with_retry(retryable=_ES_TRANSIENT)
def setup_index(index_name: str, recreate: bool = False) -> None:
    """Ensure the index exists. If `recreate` is True, drop and rebuild it."""
    es = get_es_client()
    exists = es.indices.exists(index=index_name)

    if exists and recreate:
        es.indices.delete(index=index_name)
        es.indices.create(index=index_name)
        logger.info("Recreated index %s", index_name)
    elif exists:
        logger.info("Index %s already exists; will update in place", index_name)
    else:
        es.indices.create(index=index_name)
        logger.info("Created index %s", index_name)


@with_retry(retryable=_ES_TRANSIENT)
def index_document(index_name: str, doc_id: str, data: dict[str, Any]) -> None:
    """Index a single document. Raises on ES errors — caller decides whether to continue."""
    es = get_es_client()
    es.index(index=index_name, id=doc_id, document=data)
    logger.debug("Indexed %s/%s", index_name, doc_id)


@with_retry(retryable=_ES_TRANSIENT)
def refresh_index(index_name: str) -> None:
    """Force an immediate refresh so newly indexed docs are searchable."""
    es = get_es_client()
    es.indices.refresh(index=index_name)
    logger.debug("Refreshed index %s", index_name)
