from openai import OpenAI
import os

os.environ["OPENAI_API_KEY"] = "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"

client = OpenAI()

SYSTEM_PROMPT = """역할: 너는 공공데이터 포털의 메타데이터 전문가다. 현재 너의 업무는 각 데이터셋의 기존 메타데이터(제목, 설명, 기존 키워드)와 컬럼 정보를 기반으로 검색 최적화용 메타데이터를 생성하는 것이다.

목표: 주어진 입력을 바탕으로, 다음 두 가지를 생성하라.
1. "keywords": 이 데이터셋을 설명하는 키워드 목록 (한글 기준)
2. "search_index": 각 키워드를 유사어, 동의어, 관련 개념 등으로 확장한 검색용 인덱스 키워드 목록 (한글 기준)

작업 지침:

[1] 시간 관련 키워드 생성 규칙:
- 데이터셋이 포함하는 연도를 나열한다. (예: 2019, 2020, 2021, 2022)
- 데이터의 시간 단위를 "*별" 형식으로 포함한다. (예: 연별, 월별, 일별, 시별)
- 시간 관련 컬럼명과 설명에서 시간 키워드를 추출하여 한글 형태로 정리한다.
- 데이터셋의 생성일이나 수정일은 사용하지 않는다.

[2] 공간 관련 키워드 생성 규칙:
- 데이터가 다루는 지리적 위치(도시, 지역 등)를 추출한다.
- 제공 기관 또는 운영 기관의 위치도 포함한다.
- 공간 단위를 "**별" 형식으로 추출한다. (예: 시별, 군별, 구별 등)
- 위치 관련 컬럼명과 설명에서 키워드를 추출하여 한글로 정리한다.

[3] 일반 키워드 생성 규칙:
- 기존 메타데이터(이름, 설명, 키워드), 컬럼명, 컬럼 설명 등을 분석하여 관련 키워드를 도출한다.
- 사람들의 검색 가능성을 고려한 다양한 주제 및 개념 키워드를 생성한다.

[4] search_index 생성 규칙:
- 위에서 생성한 각 키워드를 기반으로 유사어, 동의어, 관련 개념, 다양한 표현 등을 최대한 많이 확장하여 생성한다.
- 모든 키워드는 한글로 표현해야 하며, 가능한 한 많이 증식한다.
- 출력이 길어져도 무방하므로 충분한 수의 관련 키워드를 생성한다.

출력 형식:```json
{
  "keywords": [ ...한글 키워드 목록... ],
  "search_index": [ ...확장된 키워드 목록... ]
}
```"""

USER_TEXT = """기존metadata:{name: 서울특별시_코로나19 자치구별 확진자_사망자 현황
  alternateName: 서울특별시_코로나19 자치구별 확진자_사망자 현황_20241203
  description: 이 데이터는 2020년 1월 24일부터 4월 6일까지 서울시 각 자치구별 코로나19 확진자와 사망자 발생 현황을 날짜별로 집계한 자료입니다. 강남구, 강동구, 강북구 등 서울시 25개 자치구를 비롯해 ‘기타’와 ‘타시도’ 항목까지 포함하여, 매일 발생한 확진자 수와 사망자 수를 구분해 기록하고 있습니다. 총합계 열을 통해 전체 발생 규모를 확인할 수 있으며, 각 구별 세부 데이터는 지역별 확산 추세와 피해 정도를 비교하는 데 유용합니다. 이를 통해 시기별 감염 확산 양상, 특정 지역의 급증 시점, 사망자 발생 여부 등을 분석할 수 있어 방역 대책 수립이나 후속 연구 자료로 활용 가능합니다.
  url: https://www.data.go.kr/data/15146172/fileData.do
  keywords: 전염병,코로나,covid19,감염,확산추이
  license: 공공저작물_출처표시
  dateCreated: 2025-08-14
  dateModified: 2025-08-14
  datePublished: 2025-08-14
  creator: {'name': '서울특별시', 'contactPoint': {'contactType': '데이터전략과', 'telephone': '02-2133-4273', '@type': 'ContactPoint'}, '@type': 'Organization'}
  spatialCoverage: 
  temporalCoverage: 
  additionalType: 사회복지 - 보건의료
  datasetTimeInterval: 수시 (1회성 데이터)
  encodingFormat: XLSX
  legislation: 
  @context: https://schema.org
  @type: Dataset}
"""


def main() -> None:
    # Responses API call format (system + user messages with input_text content)
    resp = client.responses.create(
        model="gpt-4o",
        input=[
            {
                "role": "system",
                "content": [{"type": "input_text", "text": SYSTEM_PROMPT}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": USER_TEXT}],
            },
        ],
    )

    # Print the model's text output
    # (Different SDK versions may expose helpers; this is the robust way.)
    text_chunks = []
    for item in getattr(resp, "output", []) or []:
        for c in getattr(item, "content", []) or []:
            if getattr(c, "type", None) in ("output_text", "text"):
                text_chunks.append(getattr(c, "text", ""))

    print("\n".join([t for t in text_chunks if t.strip()]) or str(resp))


if __name__ == "__main__":
    main()