"""접근성 문장 판정과 지역 해석 규칙을 검증한다."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "legacy"))

import access_rules as rules  # noqa: E402
import regions  # noqa: E402

CASES = {
    rules.AVAILABLE: [
        "휠체어 대여 가능(2대)_무장애 편의시설", "주출입구는 턱이 없어 휠체어 접근 가능함",
        "주출입구는 단차가 있으나 경사로가 설치되어 있어 휠체어 접근 가능함", "장애인 화장실 있음",
        "장애인 전용 주차구역 3면", "출입구까지 경사가 완만함", "예약 없이 이용 가능", "안내견 동반 가능",
        "불편함 없이 이동 가능", "경사가 가파르지 않아 휠체어 이동 가능", "엘리베이터 설치되어 있음",
    ],
    rules.UNAVAILABLE: [
        "휠체어 출입 어려움", "장애인 화장실 없음", "출입구까지 턱이 있어 휠체어 접근 불가능함",
        "엘리베이터 미설치", "대여 불가", "설치되어 있지 않음", "계단이 있음", "휠체어 접근이 어렵습니다",
        "안내견 동반 제한", "엘리베이터 고장", "휠체어 접근 힘듦", "이용이 불편함",
        "계단으로 이동해야 함", "휠체어로 이동하기 불편합니다",
    ],
    rules.LIMITED: [
        "1층은 휠체어 접근 가능하나 2층은 불가능", "장애인 화장실 있으나 공사 중 이용 불가",
        "휠체어 접근 가능하지만 일부 구간 어려움",
    ],
    rules.UNKNOWN: ["", None, "정보 없음", "확인 필요", "지하철 2호선 시청역", "해당 없음"],
}


def test_classify() -> None:
    wrong = [
        (text, rules.classify(text), expected)
        for expected, texts in CASES.items() for text in texts
        if rules.classify(text) != expected
    ]
    assert not wrong, wrong
    assert rules.classify("엘리베이터 없음(단층 건물)", "elevator") == rules.UNKNOWN


def test_real_public_data_sentences() -> None:
    """2026-12-23 운영 응답에서 가져온 실제 문장. 좋은 문장을 주의로 돌리지 않는지 본다."""
    good = [
        "주출입구는 턱이 없어 휠체어 접근 가능함(수동문/회전문)", "출입구까지 경사로가 설치되어 있음(완만함)",
        "주출입구는 경사로 있어 휠체어 접근 가능함", "경사로 있음.", "출입구까지 단차 없이 연결 됨(흙 바닥재구간 있음)",
        "대여가능", "3대 보유", "동반 가능", "가능", "휠체어 무료대여(각 안내소마다 1대씩)",
        "문의 형태 : 여닫이문<br/>출입통로가 넓어 휠체어, 전동 스쿠터 사용자 진입 쉬움.<br/>경사로 있음.",
        "출입구까지 턱이 없어 휠체어 접근 가능함\n기울기 완만함 (도로길)\n경사로 폭 : 약 1m",
        "휠체어가 올라갈 수 있는 경사로가 설치되어 있음", "장애인 전용 주차구역 6대", "동쪽 순환로를 이용하면 휠체어 이용이 편리함",
        "휠체어 리프트있음(B1층 삼악산 산책길)\n엘리베이터 있음(1층)", "매표소 있음(높이 낮음)", "안내데스크 상주",
        "출입구까지 단차가 없어 휠체어 접근 가능함(산책로 휠체어 이동 용이)", "경사로 및 단차 있음",
    ]
    wrong = [(t, rules.classify(t)) for t in good if rules.classify(t) != rules.AVAILABLE]
    assert not wrong, wrong
    for text in ("자동문", "여닫이문", "홍보 리플릿", "아기침대"):
        assert rules.classify(text) == rules.UNKNOWN, text
    mixed = "장애인 전용 주차구역 2대\n골목길이라 안전 보행로가 없음."
    assert rules.classify(mixed) == rules.LIMITED
    assert rules.classify("엘리베이터 2대 고장") == rules.UNAVAILABLE
    assert rules.classify("장애인 주차구역 0대") != rules.AVAILABLE


def test_merged_sido_uses_sigungu() -> None:
    norm = regions.normalize_sido
    assert norm("전남광주통합특별시", "전남광주통합특별시 여수시 돌산읍") == "전라남도"
    assert norm("전남광주통합특별시", "전남광주통합특별시 동구 금남로") == "광주광역시"
    assert norm("전남광주통합특별시", "전남광주통합특별시") == ""
    assert norm("강원도") == "강원특별자치도"
    assert norm("전북", "전북 전주시") == "전북특별자치도"


def test_find_sigungu() -> None:
    find = regions.find_sigungu
    assert find("여수") == [("전라남도", "여수시")]
    assert find("강릉시") == [("강원특별자치도", "강릉시")]
    assert find("부산 중구") == [("부산광역시", "중구")]
    assert find("전남광주통합특별시 여수시") == [("전라남도", "여수시")]
    assert {sido for sido, _ in find("고성")} == {"강원특별자치도", "경상남도"}
    assert len(find("중구")) > 2
    assert find("해운대") == [("부산광역시", "해운대구")]
    for place in ("국립중앙박물관", "백패커스인여수", "여수 오동도", "해운대해수욕장", "중", ""):
        assert find(place) == [], place


if __name__ == "__main__":
    test_classify()
    test_real_public_data_sentences()
    test_merged_sido_uses_sigungu()
    test_find_sigungu()
    print("통과: 접근성 문장 판정과 지역 해석이 정상입니다.")
