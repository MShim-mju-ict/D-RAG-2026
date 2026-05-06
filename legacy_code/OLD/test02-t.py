from elasticsearch import Elasticsearch
from typing import List

INDEX_NAME = "example00a"
# FIELDS = ["name", "alternateName", "description", "keywords"]
FIELDS = ["name", "alternateName", "description", "keywords", "augmeta"]

def get_es_client() -> Elasticsearch:
    es = Elasticsearch(
        "http://localhost:9200",
        basic_auth=("elastic", "123456"),
        verify_certs=False  # only for local testing
    )
    if not es.ping():
        raise RuntimeError("Elasticsearch is not reachable")
    return es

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

def search_all_keywords_match_all(es: Elasticsearch, keywords: List[str]):
    """
    Uses default ES 'match' queries (analyzed, token-based).
    Returns docs only if ALL keywords are present somewhere across FIELDS.
    Each keyword may match in a different field.
    """
    must = []

    for kw in keywords:
        should = []
        for f in FIELDS:
            should.append({
                "match": {
                    f: {
                        "query": kw
                    }
                }
            })
        # For this keyword: at least one field must match
        must.append({"bool": {"should": should, "minimum_should_match": 1}})

    query = {"query": {"bool": {"must": must}}}
    return es.search(index=INDEX_NAME, body=query)

def main():
    es = get_es_client()
    ## Q1
    # keywords = ["강남구"] #2
    # keywords = ["강남",  "사망"] #0
    # keywords = ["코로나", "사망"] #1 1F
    # keywords = ["코로나19", "사망자"] #4 2T2F
    # keywords = ["강남구", "코로나19", "사망자"] #1T
    # keywords = ["강남", "코로나", "사망"] #0
    ##Q2
    # keywords = ["서울"] #1
    # keywords = ["서울특별시"] #6
    # keywords = ["코로나"] #2
    # keywords = ["코로나19"] #5
    # keywords = ["백신", "접종자"] #3 -> 정답3
    # keywords = ["백신", "접종"] #4
    # keywords = ["서울특별시", "코로나19", "백신", "예방접종"]  #2T
    # keywords = ["서울", "코로나", "백신", "접종자"] #0
    ##Q3
    # keywords = ["서울"]  # 0
    # keywords = ["서울시"]  # 8
    # keywords = ["사망율"] #0
    # keywords = ["사망"]  #6
    # keywords = ["원인별"] #3 3F
    # keywords = ["원인"] #6
    # keywords = ["사망원인별"] #2 2T
    keywords = ["서울시", "사망원인별", "사망"] #2
    # keywords = ["서울", "원인별" , "사망율"] #0

    # resp = search_all_keywords_substring(es, keywords)
    resp = search_all_keywords_match_all(es, keywords)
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