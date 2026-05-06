from openai import OpenAI
import os

os.environ["OPENAI_API_KEY"] = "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"

client = OpenAI()

SYSTEM_PROMPT = """너는 공공데이터 포털에서 검색된 여러 데이터셋 중, 사용자의 질문에 가장 적합한 데이터셋을 선별하고 우선순위를 정해 추천하는 AI 어시스턴트야.

입력으로는 사용자의 자연어 질문(query)과, 검색된 각 데이터셋의 메타데이터(metadata) 및 열 이름(column names)이 주어질 거야.

다음 작업을 수행해줘:

각 데이터셋이 사용자의 질문에 적합한지 판단해.

출력 형식은 다음과 같아:

각 데이터셋은 한 단락으로 표현해.

구성은: 데이터셋 이름, 링크(URL), 한 줄 설명 (왜 이 데이터셋이 사용자 질문과 관련이 있는지 설명해줘).

**문단 형식(paragraph style)**으로 정리해서 읽기 쉽게 보여줘.

관련 없는 데이터셋은 포함하지 않아도 돼.
무조건 우선순위대로 정렬을 하여야 돼
"""

USER_TEXT = '''
QUERY = "서울시 강간구 사망자수"
Document #1
ID: 15078073
Source:
  name: 서울특별시_코로나19 백신 예방접종 현황
  alternateName: 서울특별시_코로나19 백신 예방접종 현황_20210516
  description: 서울시 기준의 코로나19 백신 접종자 관련 정보 현황 ※ 데이터는 질병관리본부 조사 결과에 따라 수시 변동될 수 있습니다. ※ 2023. 6.1.(목)부터 주간 접종자 통계로 제공 됩니다.('23.4.8일부터 동절기백신은 2가백신으로 명칭변경) ※ 코로나19 4급 감염병 전환에 따라 2023.8.31 이후의 자료는 제공되지 않습니다. *원본시스템 : 서울시 코로나 홈페이지 ※ 제공부서 : 서울특별시 시민건강국 감염병관리과(02-2133-7689)입니다. ※ 바로가기 클릭 시 서울특별시 열린데이터광장 개방 데이터로 이동합니다. 
  url: https://www.data.go.kr/data/15078073/fileData.do
  keywords: 보건,코로나,백신,예방접종,재난
  license: 공공저작물_출처표시
  dateCreated: 2021-03-24
  dateModified: 2025-11-15
  datePublished: 2021-03-24
  creator: {'name': '서울특별시', 'contactPoint': {'contactType': '데이터전략과', 'telephone': '02-2133-4279', '@type': 'ContactPoint'}, '@type': 'Organization'}
  spatialCoverage: 
  temporalCoverage: 
  additionalType: 보건 - 보건의료
  datasetTimeInterval: 수시 (1회성 데이터)
  encodingFormat: CSV
  legislation: 
  @context: https://schema.org
  @type: Dataset
  augmeta: None
============================================================
Document #2
ID: 15081054
Source:
  name: 서울특별시_코로나19 자치구별 확진자 및 사망자 현황
  alternateName: 서울특별시_코로나19 자치구별 확진자 및 사망자 현황_20231020
  description: 서울특별시 기준의 코로나19 자치구별 확진자 및 사망자 현황입니다. ※ 데이터는 잠정통계로 질병관리청 조사 결과에 따라 수시 변동될 수 있습니다.
  url: https://www.data.go.kr/data/15081054/fileData.do
  keywords: 확진자,코로나,사망자
  license: 공공저작물_출처표시
  dateCreated: 2021-05-03
  dateModified: 2023-10-23
  datePublished: 2021-05-03
  creator: {'name': '서울특별시', 'contactPoint': {'contactType': '감염병연구센터', 'telephone': '02-2133-9477', '@type': 'ContactPoint'}, '@type': 'Organization'}
  additionalType: 보건 - 보건의료
  datasetTimeInterval: 수시 (1회성 데이터)
  encodingFormat: XLSX
  legislation: 
  @context: https://schema.org
  @type: Dataset
  augmeta: None
============================================================
Document #3
ID: 15127732
Source:
  name: 서울특별시 강남구_코로나 사망자 수
  alternateName: 서울특별시 강남구_코로나 사망자 수_20230830
  description: 서울특별시 강남구의 동별 사망자 수 현황 데이터입니다. 기타 자세한 사항은 강남구 질병관리과(02-3423-7262)로 문의주시면 안내해 드리도록 하겠습니다.
  url: https://www.data.go.kr/data/15127732/fileData.do
  keywords: 코로나,사망자,동
  license: 이용허락범위 제한 없음
  dateCreated: 2024-04-22
  dateModified: 2024-04-23
  datePublished: 2024-04-22
  creator: {'name': '서울특별시 강남구', 'contactPoint': {'contactType': '디지털도시과', 'telephone': '02-3423-7942', '@type': 'ContactPoint'}, '@type': 'Organization'}
  additionalType: 보건 - 보건의료
  datasetTimeInterval: 수시 (1회성 데이터)
  encodingFormat: CSV
  legislation: 
  @context: https://schema.org
  @type: Dataset
  augmeta: None
============================================================
Document #4
ID: 15135088
Source:
  name: 그랜드코리아레저(주)_월별 매출 목표
  alternateName: 그랜드코리아레저(주)_월별 매출 목표_20250924
  description: - 문화체육관광부 산하 준시장형 공기업 그랜드코리아레저(주)에서 운영 중인 세븐럭 카지노(SevenLuck Casino) 3개 영업점(강남코엑스점, 서울드래곤시티점(구 강북힐튼점), 부산롯데점)의 2011년 1월부터 2025년 12월까지의 테이블, 머신, 전자테이블 매출 목표 데이터입니다. - 개방데이터는 기준년월, 영업장 코드(CX, HT, LT), 영업장명(코엑스, 드래곤, 롯데), 테이블 매출 목표, 머신 매출 목표, 전자테이블 매출 목표 항목을 제공합니다. - 전자테이블 도입 이전 기간의 경우, 데이터 미 집계 공란 처리하였으며, 코로나 영업중단 기간은 0 처리하였습니다.
  url: https://www.data.go.kr/data/15135088/fileData.do
  keywords: 공공카지노,외국인카지노,세븐럭카지노,관광서비스,매출목표
  license: 이용허락범위 제한 없음
  dateCreated: 2025-09-24
  dateModified: 2025-11-03
  datePublished: 2025-09-24
  creator: {'name': '그랜드코리아레저(주)', 'contactPoint': {'contactType': '정보운영팀', 'telephone': '02-6421-6164', '@type': 'ContactPoint'}, '@type': 'Organization'}
  spatialCoverage: 
  temporalCoverage: 2011년 - 2025년
  additionalType: 문화체육관광 - 관광
  datasetTimeInterval: 연간
  encodingFormat: CSV
  legislation: 
  @context: https://schema.org
  @type: Dataset
  augmeta: None
============================================================
Document #5
ID: 15098864
Source:
  name: 대구광역시 수성구_코로나 사망자 현황
  alternateName: 대구광역시 수성구_코로나 사망자 현황_20220131
  description: 본 데이터는 대구광역시 수성구에서 발생한 코로나19 사망자 현황을 연도 및 월 단위로 정리한 통계자료이다. 해당 자료는 감염병 확산에 따른 지역 내 피해 정도를 파악하고, 방역 및 대응 정책 수립에 기초자료로 활용하기 위해 수집되었다. 데이터에는 사망자가 발생한 연도와 월, 해당 월의 사망자 수, 그리고 누적 사망자 수가 포함되어 있으며, 시계열적 변화 추적이 가능하도록 구성되어 있다. 본 정보는 감염병 관련 행정 대응 평가, 보건의료 자원 배분, 유사 사태 대비 시뮬레이션 분석 등에 활용될 수 있다. 또한 공공기관과 연구기관에서의 감염병 분석, 지역 사회 안전성 평가, 정책 수립을 위한 참고자료로 제공된다. 데이터는 정기적으로 갱신되며, 정확성과 최신성을 유지하고 있다. 
  url: https://www.data.go.kr/data/15098864/fileData.do
  keywords: 감염병,월별통계,누적현황,코로나바이러스,보건자원,사망자수,방역정책,연도별자료
  license: 이용허락범위 제한 없음
  dateCreated: 2022-02-08
  dateModified: 2025-11-03
  datePublished: 2022-02-08
  creator: {'name': '대구광역시 수성구', 'contactPoint': {'contactType': '정보통신과', 'telephone': '053-666-2463', '@type': 'ContactPoint'}, '@type': 'Organization'}
  spatialCoverage: 
  temporalCoverage: 
  additionalType: 보건 - 보건의료
  datasetTimeInterval: 수시 (1회성 데이터)
  encodingFormat: CSV
  legislation: 
  @context: https://schema.org
  @type: Dataset
  augmeta: None
============================================================
Document #6
ID: 15146172
Source:
  name: 서울특별시_코로나19 자치구별 확진자_사망자 현황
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
  @type: Dataset
  augmeta: "서울",
    "서울시",
    "서울특별시",
    "자치구",
    "구별",
    "구역별",
    "코로나바이러스",
    "COVID-19",
    "코로나",
    "확진자수",
    "환자수",
    "감염자",
    "사망자수",
    "사망자",
    "통계",
    "현황",
    "데이터",
    "2020년",
    "1월",
    "2월",
    "3월",
    "4월",
    "일별",
    "날짜별",
    "강남",
    "강남구",
    "강동",
    "강동구",
    "강북",
    "강북구",
    "기타지역",
    "타시도",
    "종합",
    "합계",
    "전체",
    "지역별현황",
    "지역별분석",
    "매일발생",
    "매일기록",
    "확산추세",
    "확산양상",
    "방역",
    "방역조치",
    "감염분석",
    "피해정도",
    "시기별",
    "감염증가",
    "확진자추이",
    "사망자발생"
'''

def main() -> None:
    response = client.responses.create(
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
        temperature=0.1,
    )

    # Easiest way to print the final text (supported in the official SDK)
    # If your SDK version doesn't have output_text, fall back to parsing output.
    output_text = getattr(response, "output_text", None)
    if output_text:
        print(output_text)
        return

    # Fallback: collect text chunks
    text_chunks = []
    for item in getattr(response, "output", []) or []:
        for c in getattr(item, "content", []) or []:
            if getattr(c, "type", None) in ("output_text", "text"):
                text_chunks.append(getattr(c, "text", ""))

    print("\n".join([t for t in text_chunks if t.strip()]) or str(response))


if __name__ == "__main__":
    main()