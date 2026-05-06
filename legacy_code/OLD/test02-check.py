from elasticsearch import Elasticsearch

# INDEX_NAME = "example00a"
INDEX_NAME = "example01"


def get_es_client() -> Elasticsearch:
    es = Elasticsearch(
        "http://localhost:9200",
        basic_auth=("elastic", "123456"),
        verify_certs=False  # only for local testing
    )
    if not es.ping():
        raise RuntimeError("Elasticsearch is not reachable")
    return es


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


def main():
    es = get_es_client()
    print_all_documents(es)


if __name__ == "__main__":
    main()
