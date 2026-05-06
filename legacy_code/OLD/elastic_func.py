import json
import os
from typing import Any, Dict, List
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

INDEX_NAME = "example01"

# Base directory where your JSON files live
DATA_DIR = os.path.join("../DATA/sample", "Q1")
# filenames you want to ingest (must exist in DATA_DIR)
JSON_FILES = [
    "15078073.json",
    "15081054.json",
    "15127732.json",
    "15135088.json",
    "15146172.json",
    "15098864.json"
]

FIELDS = ["name", "alternateName", "description", "keywords", "augmeta"]

# HARD-CODED UPDATE TARGET
DOC_ID = "15146172"   # filename without .json
NEW_AUGMETA = '''"서울", "서울시", "서울특별시", "자치구", "구별", "구역별", "코로나바이러스", "COVID-19", "코로나", "확진자수", "환자수", "감염자", "사망자수", "사망자", "통계", "현황", "데이터", "2020년", "1월", "2월", "3월", "4월", "일별", "날짜별", "강남", "강남구", "강동", "강동구", "강북", "강북구", "기타지역", "타시도", "종합", "합계", "전체", "지역별현황", "지역별분석", "매일발생", "매일기록", "확산추세", "확산양상", "방역", "방역조치", "감염분석", "피해정도", "시기별", "감염증가", "확진자추이", "사망자발생"'''



def main() -> None:
    es = get_es_client()

    ## create new evaluation
    create_index_reset(es)
    bulk_insert_with_filename_id(es, DATA_DIR, JSON_FILES)
    print("Documents inserted (augmeta left empty)")

    ## check all documents in evaluation
    print_all_documents(es)

    ## update sugmeta for a doc
    response = update_augmeta(es, DOC_ID, NEW_AUGMETA)

    print("Update result:")
    print("Index:", response["_index"])
    print("ID:", response["_id"])
    print("Result:", response["result"])

    ## search keyword
    keywords = ["강남", "코로나", "사망"]

    resp = search_all_keywords_substring(es, keywords)
    total = resp["hits"]["total"]["value"]
    print(f"\nTotal hits for ALL keywords {keywords}: {total}\n")

    for i, hit in enumerate(resp["hits"]["hits"], start=1):
        print("=" * 60)
        print(f"Result #{i}  ID={hit['_id']}  score={hit['_score']}")
        src = hit["_source"]
        for f in FIELDS:
            if f in src:
                print(f"{f}: {src[f]}")



if __name__ == "__main__":
    main()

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


def print_all_documents(es: Elasticsearch):
    """
    Print all documents from the evaluation.
    Uses scrolling so it works even if the evaluation grows.
    """
    page_size = 10

    response = es.search(
        index=INDEX_NAME,
        scroll="2m",
        size=page_size,
        body={"query": {"match_all": {}}}
    )

    scroll_id = response["_scroll_id"]
    hits = response["hits"]["hits"]

    total = response["hits"]["total"]["value"]
    print(f"\nTotal documents in evaluation '{INDEX_NAME}': {total}\n")

    count = 0
    while hits:
        for hit in hits:
            count += 1
            print("=" * 60)
            print(f"Document #{count}")
            print("ID:", hit["_id"])
            print("Source:")
            for k, v in hit["_source"].items():
                print(f"  {k}: {v}")

        response = es.scroll(scroll_id=scroll_id, scroll="2m")
        hits = response["hits"]["hits"]

    es.clear_scroll(scroll_id=scroll_id)

def update_augmeta(es: Elasticsearch, doc_id: str, augmeta_value: str):
    """
    Update the augmeta field of a single document.
    """
    response = es.update(
        index=INDEX_NAME,
        id=doc_id,
        body={
            "doc": {
                "augmeta": augmeta_value
            }
        }
    )
    return response

def search_all_keywords_substring(es: Elasticsearch, keywords: List[str]):
    # Each keyword must appear (as substring) in ANY of the fields
    must = []
    for kw in keywords:
        should = []
        for f in FIELDS:
            should.append({"wildcard": {f: {"value": f"*{kw}*"}}})
        must.append({"bool": {"should": should, "minimum_should_match": 1}})

    query = {"query": {"bool": {"must": must}}}
    return es.search(index=INDEX_NAME, body=query)