import json
import os
from typing import Any, Dict, List
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

INDEX_NAME = "example01"

# Base directory where your JSON files live
DATA_DIR = os.path.join("../DATA/sample/Q1")

# ✅ Hard-code the filenames you want to ingest (must exist in DATA_DIR)
JSON_FILES = [
    "15078073.json",
    "15081054.json",
    "15127732.json",
    "15135088.json",
    "15146172.json",
    "15098864.json"
]


def get_es_client() -> Elasticsearch:
    es = Elasticsearch(
        "http://localhost:9200",
        basic_auth=("elastic", "123456"),
        verify_certs=False  # only for local testing
    )
    if not es.ping():
        raise RuntimeError("Elasticsearch is not reachable")
    return es

def create_index_reset(es: Elasticsearch) -> None:
    if es.indices.exists(index=INDEX_NAME):
        es.indices.delete(index=INDEX_NAME)

    mapping = {
        "mappings": {
            "properties": {
                # 🔹 Existing dataset metadata
                "name": {"type": "text"},
                "alternateName": {"type": "text"},
                "description": {"type": "text"},
                "url": {"type": "keyword"},
                "keywords": {"type": "text"},
                "license": {"type": "keyword"},
                "dateCreated": {"type": "date"},
                "dateModified": {"type": "date"},
                "datePublished": {"type": "date"},
                "additionalType": {"type": "text"},
                "datasetTimeInterval": {"type": "text"},
                "encodingFormat": {"type": "keyword"},
                "legislation": {"type": "text"},
                "@context": {"type": "keyword"},
                "@type": {"type": "keyword"},
                "creator": {
                    "properties": {
                        "name": {"type": "text"},
                        "@type": {"type": "keyword"},
                        "contactPoint": {
                            "properties": {
                                "contactType": {"type": "text"},
                                "telephone": {"type": "keyword"},
                                "@type": {"type": "keyword"},
                            }
                        },
                    }
                },

                # ✅ NEW FIELD for later metadata augmentation
                "augmeta": {
                    "type": "text"
                }
            }
        }
    }

    es.indices.create(index=INDEX_NAME, body=mapping)
    print(f"Index recreated with augmeta field: {INDEX_NAME}")


def load_json(filepath: str) -> Dict[str, Any]:
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def bulk_insert_with_filename_id(
    es: Elasticsearch,
    data_dir: str,
    filenames: List[str]
) -> None:
    actions = []

    for filename in filenames:
        doc_id = os.path.splitext(filename)[0]
        data = load_json(os.path.join(data_dir, filename))

        # ✅ Explicitly set augmeta to null
        data["augmeta"] = None

        actions.append({
            "_index": INDEX_NAME,
            "_id": doc_id,
            "_source": data
        })

    bulk(es, actions)
    es.indices.refresh(index=INDEX_NAME)


def main() -> None:
    es = get_es_client()
    create_index_reset(es)
    bulk_insert_with_filename_id(es, DATA_DIR, JSON_FILES)
    print("Documents inserted (augmeta left empty)")


if __name__ == "__main__":
    main()