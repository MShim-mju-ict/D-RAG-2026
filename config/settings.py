"""Static project settings. Tweak here, not in module code."""
from __future__ import annotations

# Elasticsearch
ES_URL: str = "http://localhost:9200"
ES_REQUEST_TIMEOUT: int = 30
ES_VERIFY_CERTS: bool = False
ES_INDEX_NAME: str = "new-test01"

# Evaluation
EVAL_TOP_K: int = 5
EVAL_TOTAL_RELEVANT: int = 3
