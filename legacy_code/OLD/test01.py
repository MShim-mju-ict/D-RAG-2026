from elasticsearch import Elasticsearch, helpers

INDEX_NAME = "sample_docs"

# 1. Connect to Elasticsearch
es = Elasticsearch(
    "http://localhost:9200",
    basic_auth=("elastic", "123456"),
    verify_certs=False  # only for local testing
)

# Test connection
if not es.ping():
    raise RuntimeError("Elasticsearch is not reachable")
print("Connected to Elasticsearch")

# 2. Create evaluation with mapping
if es.indices.exists(index=INDEX_NAME):
    es.indices.delete(index=INDEX_NAME)

mapping = {
    "mappings": {
        "properties": {
            "title": {"type": "text"},
            "category": {"type": "keyword"},
            "description": {"type": "text"}
        }
    }
}

es.indices.create(index=INDEX_NAME, body=mapping)
print("Index created")

# 3. Insert 3 documents
docs = [
    {
        "_index": INDEX_NAME,
        "_id": "1",
        "_source": {
            "title": "Seoul weather forecast",
            "category": "weather",
            "description": "KMA mid-term forecast with temperature and wave data"
        }
    },
    {
        "_index": INDEX_NAME,
        "_id": "2",
        "_source": {
            "title": "Bus routes in Seoul",
            "category": "transport",
            "description": "Public transit routes and bus stop locations"
        }
    },
    {
        "_index": INDEX_NAME,
        "_id": "3",
        "_source": {
            "title": "Climate data archive",
            "category": "weather",
            "description": "Historical climate observations and long-range outlook"
        }
    }
]

helpers.bulk(es, docs)
es.indices.refresh(index=INDEX_NAME)
print("Documents indexed")

# 4. OR search across all columns
or_query = {
    "query": {
        "multi_match": {
            "query": "Seoul weather",
            "fields": ["title", "category", "description"],
            "operator": "or"
        }
    }
}

or_result = es.search(index=INDEX_NAME, body=or_query)
print("\nOR search results:")
for hit in or_result["hits"]["hits"]:
    print(hit["_source"])

# 5. AND search across all columns
and_query = {
    "query": {
        "multi_match": {
            "query": "Seoul weather",
            "fields": ["title", "category", "description"],
            "operator": "and"
        }
    }
}

and_result = es.search(index=INDEX_NAME, body=and_query)
print("\nAND search results:")
for hit in and_result["hits"]["hits"]:
    print(hit["_source"])

# 6. Exact keyword match (category)
term_query = {
    "query": {
        "term": {
            "category": "weather"
        }
    }
}

term_result = es.search(index=INDEX_NAME, body=term_query)
print("\nExact category=weather results:")
for hit in term_result["hits"]["hits"]:
    print(hit["_source"])

# 7. Combined exact + full-text search
bool_query = {
    "query": {
        "bool": {
            "filter": [
                {"term": {"category": "weather"}}
            ],
            "must": [
                {
                    "multi_match": {
                        "query": "forecast temperature",
                        "fields": ["title", "description"],
                        "operator": "and"
                    }
                }
            ]
        }
    }
}

bool_result = es.search(index=INDEX_NAME, body=bool_query)
print("\nCombined filter + full-text results:")
for hit in bool_result["hits"]["hits"]:
    print(hit["_source"])
