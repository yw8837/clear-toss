# -*- coding: utf-8 -*-
"""시도·시군구 이름을 해석한다.

두 가지 문제를 막기 위해 분리했다.

1. 2026-07-01 출범한 '전남광주통합특별시'는 옛 광주와 전남을 함께 부르는 이름이다.
   시도 이름만 보면 어느 쪽인지 알 수 없으므로 반드시 시군구로 구분한다.
   (이동지원센터처럼 옛 시도 이름으로 쌓인 데이터를 계속 찾기 위해서다.)
2. '강릉', '여수'처럼 시군구만 입력하면 이름이 비슷한 장소 한 곳이 아니라
   그 지역 전체를 찾아야 한다.
"""
from __future__ import annotations

MERGED_SIDO = "전남광주통합특별시"

SIDO_SHORT = {
    "서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시",
    "인천": "인천광역시", "광주": "광주광역시", "대전": "대전광역시",
    "울산": "울산광역시", "세종": "세종특별자치시", "경기": "경기도",
    "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도",
    "전북": "전북특별자치도", "전남": "전라남도", "경북": "경상북도",
    "경남": "경상남도", "제주": "제주특별자치도",
}
_SIDO_ALIASES = {
    "강원도": "강원특별자치도", "전라북도": "전북특별자치도", "제주도": "제주특별자치도",
    "서울시": "서울특별시", "부산시": "부산광역시", "대구시": "대구광역시",
    "인천시": "인천광역시", "대전시": "대전광역시", "울산시": "울산광역시",
    "세종시": "세종특별자치시",
}

# 인천은 2026-07-01 개편 전 이름(중구·동구·서구)도 남긴다. 옛 주소가 섞여 있기 때문이다.
SIGUNGU = {
    "서울특별시": "종로구 중구 용산구 성동구 광진구 동대문구 중랑구 성북구 강북구 도봉구 노원구 은평구 서대문구 마포구 양천구 강서구 구로구 금천구 영등포구 동작구 관악구 서초구 강남구 송파구 강동구",
    "부산광역시": "중구 서구 동구 영도구 부산진구 동래구 남구 북구 해운대구 사하구 금정구 강서구 연제구 수영구 사상구 기장군",
    "대구광역시": "중구 동구 서구 남구 북구 수성구 달서구 달성군 군위군",
    "인천광역시": "제물포구 영종구 서해구 검단구 미추홀구 연수구 남동구 부평구 계양구 강화군 옹진군 중구 동구 서구",
    "광주광역시": "동구 서구 남구 북구 광산구",
    "대전광역시": "동구 중구 서구 유성구 대덕구",
    "울산광역시": "중구 남구 동구 북구 울주군",
    "세종특별자치시": "",
    "경기도": "수원시 성남시 의정부시 안양시 부천시 광명시 평택시 동두천시 안산시 고양시 과천시 구리시 남양주시 오산시 시흥시 군포시 의왕시 하남시 용인시 파주시 이천시 안성시 김포시 화성시 광주시 양주시 포천시 여주시 연천군 가평군 양평군",
    "강원특별자치도": "춘천시 원주시 강릉시 동해시 태백시 속초시 삼척시 홍천군 횡성군 영월군 평창군 정선군 철원군 화천군 양구군 인제군 고성군 양양군",
    "충청북도": "청주시 충주시 제천시 보은군 옥천군 영동군 증평군 진천군 괴산군 음성군 단양군",
    "충청남도": "천안시 공주시 보령시 아산시 서산시 논산시 계룡시 당진시 금산군 부여군 서천군 청양군 홍성군 예산군 태안군",
    "전북특별자치도": "전주시 군산시 익산시 정읍시 남원시 김제시 완주군 진안군 무주군 장수군 임실군 순창군 고창군 부안군",
    "전라남도": "목포시 여수시 순천시 나주시 광양시 담양군 곡성군 구례군 고흥군 보성군 화순군 장흥군 강진군 해남군 영암군 무안군 함평군 영광군 장성군 완도군 진도군 신안군",
    "경상북도": "포항시 경주시 김천시 안동시 구미시 영주시 영천시 상주시 문경시 경산시 의성군 청송군 영양군 영덕군 청도군 고령군 성주군 칠곡군 예천군 봉화군 울진군 울릉군",
    "경상남도": "창원시 진주시 통영시 사천시 김해시 밀양시 거제시 양산시 의령군 함안군 창녕군 고성군 남해군 하동군 산청군 함양군 거창군 합천군",
    "제주특별자치도": "제주시 서귀포시",
}
SIGUNGU = {sido: names.split() for sido, names in SIGUNGU.items()}
_GWANGJU = set(SIGUNGU["광주광역시"])
_JEONNAM = set(SIGUNGU["전라남도"])


def normalize_sido(raw: str, full_address: str = "") -> str:
    """주소의 시도 표기를 데이터에 쌓인 시도 이름으로 맞춘다.

    통합특별시인데 시군구를 알 수 없으면 빈 문자열을 돌려준다. 엉뚱한 지역의
    전화번호를 보여주느니 보여주지 않는 편이 낫기 때문이다.
    """
    raw = (raw or "").strip()
    if not raw:
        return ""
    if raw.startswith("전남광주"):
        parts = (full_address or "").split()
        if any(part in _GWANGJU for part in parts[:3]):
            return "광주광역시"
        if any(part in _JEONNAM for part in parts[:3]):
            return "전라남도"
        return ""
    if raw in SIGUNGU:
        return raw
    return _SIDO_ALIASES.get(raw) or SIDO_SHORT.get(raw) or raw


def address_prefixes(sido: str) -> list[str]:
    """이 시도의 주소 첫 낱말로 나올 수 있는 표기."""
    out = [sido]
    out += [alias for alias, standard in _SIDO_ALIASES.items() if standard == sido]
    out += [short for short, standard in SIDO_SHORT.items() if standard == sido]
    if sido in ("광주광역시", "전라남도"):
        out.append(MERGED_SIDO)
    return out


def _stem(name: str) -> str:
    return name[:-1]


def find_sigungu(query: str) -> list[tuple[str, str]]:
    """입력이 시군구 이름이면 (시도, 시군구) 후보를 돌려준다.

    후보가 둘 이상이면 이름만으로는 어디인지 정할 수 없다는 뜻이다.
    시군구가 아니면 빈 목록이므로 호출한 쪽은 장소 이름으로 다룬다.
    """
    words = (query or "").split()
    if not words or len(words) > 2:
        return []
    name = words[-1]
    scope = None
    if len(words) == 2:
        if words[0].startswith("전남광주"):
            scope = {"광주광역시", "전라남도"}
        else:
            scope = {normalize_sido(words[0])}
            if not scope <= set(SIGUNGU):
                return []

    exact, short = [], []
    for sido, names in SIGUNGU.items():
        if scope is not None and sido not in scope:
            continue
        for full in names:
            if name == full:
                exact.append((sido, full))
            # '중', '동' 같은 한 글자 줄임말은 지역으로 보지 않는다.
            elif len(name) >= 2 and name == _stem(full):
                short.append((sido, full))
    return exact or short


def is_whole_sido(query: str) -> str:
    """'전남광주통합특별시'처럼 시도 전체를 부르는 이름이면 검색용 이름을 준다."""
    return "전남" if (query or "").strip() in (MERGED_SIDO, "전남광주") else ""
