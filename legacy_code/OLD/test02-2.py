import json
import os
from typing import Any, Dict, List, Optional
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

# INDEX_NAME = "example00a"
INDEX_NAME = "example01"

# Base directory where your JSON files live
DATA_DIR = os.path.join("../DATA/sample/Q1")

# If True, includes JSON files in subfolders as well
RECURSIVE = False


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
                "augmeta": {"type": "text"}
            }
        }
    }

    es.indices.create(index=INDEX_NAME, body=mapping)
    print(f"Index recreated with augmeta field: {INDEX_NAME}")


def load_json(filepath: str) -> Dict[str, Any]:
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def list_json_files(data_dir: str, recursive: bool = False) -> List[str]:
    """
    Returns a list of JSON file paths.
    - If recursive=False: returns full paths for *.json in data_dir only
    - If recursive=True: returns full paths for *.json under data_dir (walk)
    """
    if not os.path.isdir(data_dir):
        raise FileNotFoundError(f"DATA_DIR not found or not a directory: {data_dir}")

    json_paths: List[str] = []

    if recursive:
        for root, _, files in os.walk(data_dir):
            for fn in files:
                if fn.lower().endswith(".json"):
                    json_paths.append(os.path.join(root, fn))
    else:
        for fn in os.listdir(data_dir):
            if fn.lower().endswith(".json"):
                json_paths.append(os.path.join(data_dir, fn))

    json_paths.sort()
    return json_paths


def bulk_insert_with_filename_id(
    es: Elasticsearch,
    json_filepaths: List[str],
    base_dir_for_id: Optional[str] = None
) -> None:
    """
    Inserts all json files.
    Doc _id is derived from the filename (no extension).
    If you have duplicate filenames across subfolders, pass base_dir_for_id
    to generate IDs based on relative paths to avoid collisions.
    """
    if not json_filepaths:
        raise ValueError("No JSON files found to ingest.")

    actions = []
    for path in json_filepaths:
        filename = os.path.basename(path)
        doc_id = os.path.splitext(filename)[0]

        # Optional collision-safe ID (use relative path)
        if base_dir_for_id is not None:
            rel = os.path.relpath(path, base_dir_for_id)
            rel_no_ext = os.path.splitext(rel)[0]
            doc_id = rel_no_ext.replace(os.sep, "__")  # make it ES-id friendly

        data = load_json(path)

        # ✅ Explicitly set augmeta to null (or keep existing if present)
        data.setdefault("augmeta", None)

        actions.append({
            "_index": INDEX_NAME,
            "_id": doc_id,
            "_source": data
        })

    bulk(es, actions)
    es.indices.refresh(index=INDEX_NAME)
    print(f"Inserted {len(actions)} documents into {INDEX_NAME}")


def main() -> None:
    es = get_es_client()
    create_index_reset(es)

    json_paths = list_json_files(DATA_DIR, recursive=RECURSIVE)

    # If recursive ingest is on, avoid ID collisions using relative-path-based IDs
    base_dir_for_id = DATA_DIR if RECURSIVE else None

    bulk_insert_with_filename_id(es, json_paths, base_dir_for_id=base_dir_for_id)
    print("Documents inserted (augmeta left empty)")


if __name__ == "__main__":
    main()
