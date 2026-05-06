from elasticsearch import Elasticsearch

es = Elasticsearch(
    "http://localhost:9200",
    basic_auth=("elastic", "123456"),
    verify_certs=False  # only for local testing
)

print(es.ping())
print(es.info())