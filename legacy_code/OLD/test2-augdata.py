from elasticsearch import Elasticsearch

INDEX_NAME = "example01"

# 🔒 HARD-CODED UPDATE TARGET
DOC_ID = "15146172"   # filename without .json
NEW_AUGMETA = '''"서울", "서울시", "서울특별시", "자치구", "구별", "구역별", "코로나바이러스", "COVID-19", "코로나", "확진자수", "환자수", "감염자", "사망자수", "사망자", "통계", "현황", "데이터", "2020년", "1월", "2월", "3월", "4월", "일별", "날짜별", "강남", "강남구", "강동", "강동구", "강북", "강북구", "기타지역", "타시도", "종합", "합계", "전체", "지역별현황", "지역별분석", "매일발생", "매일기록", "확산추세", "확산양상", "방역", "방역조치", "감염분석", "피해정도", "시기별", "감염증가", "확진자추이", "사망자발생"'''


def get_es_client() -> Elasticsearch:
    es = Elasticsearch(
        "http://localhost:9200",
        basic_auth=("elastic", "123456"),
        verify_certs=False  # only for local testing
    )
    if not es.ping():
        raise RuntimeError("Elasticsearch is not reachable")
    return es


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


def main():
    es = get_es_client()

    response = update_augmeta(es, DOC_ID, NEW_AUGMETA)

    print("Update result:")
    print("Index:", response["_index"])
    print("ID:", response["_id"])
    print("Result:", response["result"])


if __name__ == "__main__":
    main()
