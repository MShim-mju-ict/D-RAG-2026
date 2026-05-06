"""Elasticsearch client. Lazy singleton; pings once on first creation."""
from __future__ import annotations

from functools import lru_cache

from elasticsearch import Elasticsearch

from config import secrets, settings


@lru_cache(maxsize=1)
def get_es_client() -> Elasticsearch:
    es = Elasticsearch(
        settings.ES_URL,
        basic_auth=(secrets.ES_USERNAME, secrets.ES_PASSWORD),
        verify_certs=settings.ES_VERIFY_CERTS,
        request_timeout=settings.ES_REQUEST_TIMEOUT,
    )
    if not es.ping():
        raise RuntimeError(f"Elasticsearch is not reachable at {settings.ES_URL}")
    return es
