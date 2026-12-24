"""시군구 검색, 주의사항 분리, 이동지원 지역을 외부 호출 없이 검증한다."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "legacy"))

import server  # noqa: E402


def item(cid, title, addr, acc, x="127.66", y="34.76"):
    return {"id": cid, "type": 12, "category": "관광지", "title": title, "addr": addr, "mapx": x, "mapy": y,
            "image": "", "tel": "", "accessibility": acc, "source_fetched_at": "2026-08-20T00:00:00+00:00", "dist": None}


GOOD = {"wheelchair": "휠체어 대여 가능", "exit": "휠체어 접근 가능", "restroom": "장애인 화장실 있음"}
YEOSU = "전남광주통합특별시 여수시 돌산읍 1"
PLACES = [
    item("1", "확인된 공원", YEOSU, GOOD),
    item("2", "입구가 막힌 곳", YEOSU, {"wheelchair": "휠체어 대여 가능", "exit": "휠체어 출입 어려움", "elevator": "휠체어 이용 가능"}),
    item("3", "부정만 적힌 곳", YEOSU, {"exit": "휠체어 접근 불가", "restroom": "장애인 화장실 없음", "elevator": "없음"}),
]
seen: dict[str, list] = {"region": [], "taxi": [], "destination": []}


def setup() -> None:
    for calls in seen.values():
        calls.clear()

    def region_places(sido, sigungu, category, limit=400):
        seen["region"].append((sido, sigungu, category))
        return PLACES if category == "관광지" else []

    def taxi(sigungu, sido=""):
        seen["taxi"].append((sido, sigungu))
        return [{"센터": f"{sido} 센터", "예약전화": "000", "휠체어차량": "1대"}]

    def destination(query, limit=10):
        seen["destination"].append(query)
        return [p for p in PLACES if p["title"] == query]

    server.db.region_accessibility_places = region_places
    server.db.transport_center = taxi
    server.db.find_accessibility_destination = destination
    server.db.nearby_accessibility_places = lambda *_a, **_k: ([], 0)
    server.db.diaper_stations = lambda *_a, **_k: []
    server.apis.geocode = lambda _r: ("127.66", "34.76")
    server.apis.kakao_search = lambda *_a, **_k: []
    server.apis.kakao_nearby = lambda *_a, **_k: []
    server.apis.search_by_location = lambda *_a, **_k: ([], 0)
    server.apis.search_by_keyword = lambda *_a, **_k: ([], 0)
    server.apis.get_weather = lambda *_a, **_k: {}


def test_region_search_survives_map_outage() -> None:
    setup()
    asked = []
    server.apis.geocode = lambda _r: (None, None)
    server.db.region_center = lambda sido, sigungu="": asked.append((sido, sigungu)) or ("127.66", "34.76")
    assert server._recommend("여수", "휠체어")["추천_관광지"], "지도 검색이 멈춰도 가진 자료로 찾아야 합니다"
    assert asked == [("전라남도", "여수시")]
    server._recommend("부산", "휠체어")
    assert asked[-1] == ("부산광역시", "")


def test_says_so_when_places_are_elsewhere() -> None:
    setup()
    original = server._collect_verified, server._collect_in_region
    try:
        found = server._recommend("여수", "휠체어")
        assert "다른 지역" not in found["안내"]
        server._collect_in_region = lambda *_a, **_k: ([], 0)
        server._collect_verified = lambda *_a, **_k: (found["추천_관광지"] * 2, 2)
        other = server._recommend("여수", "휠체어")
        assert other["안내"].startswith("여수시에서는") and other["다른_지역"] and "다른_지역" not in found
    finally:
        server._collect_verified, server._collect_in_region = original


def test_city_name_lists_the_city() -> None:
    setup()
    result = server._recommend("여수", "휠체어")
    assert [p["이름"] for p in result["추천_관광지"]] == ["확인된 공원"]
    assert ("전라남도", "여수시", "관광지") in seen["region"]
    assert seen["taxi"] == [("전라남도", "여수시")], seen["taxi"]
    assert not seen["destination"], "도시 이름을 장소로 찾으면 안 됩니다"
    assert "100%" not in result["안내"] + result["표시카드"]


def test_ambiguous_name_asks() -> None:
    setup()
    result = server._recommend("고성", "휠체어")
    assert result["지역_후보"] == ["강원특별자치도 고성군", "경상남도 고성군"]
    assert not result["추천_관광지"]


def test_negative_text_is_caution_not_point() -> None:
    setup()
    place = server._recommend("부정만 적힌 곳", "휠체어")["추천_관광지"][0]
    assert place["안심포인트"] == [] and place["접근성"] == [] and place["검증항목수"] == 0
    assert len(place["주의사항"]) == 3
    assert place["목적지상태"] == "difficult"
    blocked = server._recommend("입구가 막힌 곳", "휠체어")["추천_관광지"][0]
    assert blocked["목적지상태"] == "difficult"
    assert all("어려움" not in point for point in blocked["안심포인트"])
    assert blocked["정보수집일"] == "2026-08-20"


def test_no_place_still_gives_support() -> None:
    setup()
    server.db.region_accessibility_places = lambda *_a, **_k: []
    result = server._recommend("순천", "휠체어")
    assert result["추천_관광지"] == [] and result["장애인콜택시"][0]["센터"] == "전라남도 센터"


def test_center_must_serve_the_area() -> None:
    import db

    row = lambda name, area: (name, "", 1, "", area)  # noqa: E731
    assert db._serves(row("전남광역이동지원센터", ""), "여수시", "전라남도")
    assert db._serves(row("동부센터", "여수시, 순천시"), "여수시", "전라남도")
    assert not db._serves(row("목포이동지원센터", "목포시"), "여수시", "전라남도")


def test_sync_splits_merged_sido() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from sync_accessibility import split_address

    assert split_address(YEOSU, "광주") == ("전라남도", "여수시")
    assert split_address("전남광주통합특별시 동구 금남로 1", "전남") == ("광주광역시", "동구")
    assert split_address("강원도 강릉시 창해로 1", "강원") == ("강원특별자치도", "강릉시")
    assert split_address("", "제주") == ("제주특별자치도", "")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("통과: 시군구 검색·주의사항 분리·이동지원 지역이 정상입니다.")
