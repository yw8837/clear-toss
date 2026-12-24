"""장소·지역 페이지와 이용 단계 합계를 검증한다.

TEST_PG_PORT를 주면 실제 PostgreSQL의 자료로 페이지와 사이트맵까지 확인한다.
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.environ["WARMUP_ON_START"] = "0"
PG_PORT = os.environ.get("TEST_PG_PORT", "")
if PG_PORT:
    os.environ.update(SUPABASE_HOST="127.0.0.1", SUPABASE_PORT=PG_PORT, SUPABASE_USER="postgres",
                      SUPABASE_DB="postgres", SUPABASE_PW="local-test")

from fastapi.testclient import TestClient  # noqa: E402

from app import main, place_pages, usage  # noqa: E402

client = TestClient(main.app)
TODAY = date.today()
ROW = {"content_id": "7", "title": "시험 <b>전시관</b>", "category": "관광지", "address": "부산광역시 영도구 전망로 1",
       "phone": "051-000-0000", "fetched": TODAY,
       "accessibility": {"exit": "주출입구는 계단으로 이어져 휠체어 출입 어려움", "restroom": "장애인 화장실 있음_무장애 편의시설"}}
CHECK = {"content_id": "7", "place_name_normalized": "시험", "address": "부산광역시 영도구", "contributor": "surveyor",
         "checked_on": TODAY - timedelta(days=400), "measurements": {"entrance_door_width": 88.5, "elevator": False}, "photo_count": 0}


def test_place_page_says_only_what_is_known() -> None:
    page = place_pages.render_place(dict(ROW), [CHECK]).body.decode()
    assert "<b>전시관</b>" not in page and "&lt;b&gt;" in page, "자료의 글은 태그로 읽히면 안 됩니다"
    assert "이용하기 어렵다고 적혀 있어요" in page and "이용할 수 있다고 적혀 있어요" in page
    assert "88.5cm" in page and "없어요" in page and "1년이 지나 다시 확인이 필요해요" in page
    missing = page.split("아직 직접 재지 못한 것")[1]
    assert "입구 턱 높이" in missing and "출입문 폭" not in missing
    assert "noindex" not in page and "<script" not in page
    for claim in ("완전 무장애", "100%"):
        assert claim not in page.split("</style>")[1]


def test_empty_place_is_not_indexed() -> None:
    page = place_pages.render_place({**ROW, "accessibility": {}}, []).body.decode()
    assert "noindex" in page and "공공데이터에 적힌 내용" not in page


def test_english_page() -> None:
    page = place_pages.render_place_en(dict(ROW), [CHECK]).body.decode()
    assert '<html lang="en">' in page and 'hreflang="ko"' in page and "&lt;b&gt;" in page
    assert "88.5 cm (34.8 in)" in page and "More than a year old" in page
    assert "Listed as difficult or not available" in page and 'lang="ko">주출입구는 계단으로' in page
    assert "+82-51-000-0000" in page and "Busan" in page
    assert "Entrance step" in page.split("Not measured yet")[1] or "step" in page.split("Not measured yet")[1].lower()
    assert place_pages._phone_from_abroad("1588-1234, 02)123-4567") == "1588-1234, +82-2-123-4567"
    from server import ACCESS_LABEL
    import regions
    assert set(ACCESS_LABEL) == set(place_pages.ACCESS_EN) and set(regions.SIGUNGU) == set(place_pages.SIDO_EN)
    assert all(item["labelEn"] for item in place_pages.STANDARD["items"])


def test_region_names() -> None:
    assert place_pages.region_of("부산 영도구 1") == ("부산광역시", "영도구")
    assert place_pages.region_of("전남광주통합특별시 여수시 1") == ("전라남도", "여수시")
    assert place_pages.region_of("세종특별자치시 조치원읍 1") == ("세종특별자치시", "전체")
    assert place_pages.region_of("부산광역시") is None
    assert place_pages.region_of(None) is None


def test_failure_is_not_a_missing_page() -> None:
    original = place_pages._rows
    place_pages._index = None
    try:
        def broken(*_args):
            raise RuntimeError("db down")

        place_pages._rows = broken
        for path in ("/place/7", "/region", "/region/부산광역시/영도구", "/sitemap.xml",
                     "/en/place/7", "/en/region", "/en/region/busan"):
            response = client.get(path)
            assert response.status_code == 503 and "db down" not in response.text, path
    finally:
        place_pages._rows = original
    assert client.get("/place/abc").status_code == 404
    robots = client.get("/robots.txt").text
    assert "Sitemap: https://" in robots


def test_usage_accepts_only_known_steps() -> None:
    original, seen = main.add_usage, []
    try:
        main.add_usage = lambda event, source: seen.append((event, source))
        main._usage_times.clear()
        assert client.post("/api/v1/usage", json={"event": "visit", "from": "place"}).status_code == 204
        for bad in ({"event": "hack"}, {"event": "visit", "from": "부산"}, {"event": "visit", "widthCm": 65}):
            assert client.post("/api/v1/usage", json=bad).status_code == 422
        assert seen == [("visit", "place")]
    finally:
        main.add_usage = original
        main._usage_times.clear()


def test_with_database() -> None:
    if not PG_PORT:
        print("건너뜀: TEST_PG_PORT가 없어 실제 DB 페이지는 확인하지 않았습니다.")
        return
    conn = place_pages._db_conn()
    with conn, conn.cursor() as cur:
        for name in ("001_accessibility_places.sql", "002_field_checks.sql", "005_field_check_rewards.sql", "004_usage_daily.sql", "004_usage_daily.sql"):
            cur.execute((BACKEND / "sql" / name).read_text(encoding="utf-8"))
        cur.execute("delete from usage_daily; delete from accessibility_places; delete from field_checks")
        for cid, title, address, access in (("7", "시험관", "부산광역시 영도구 1", '{"restroom": "장애인 화장실 있음"}'),
                                            ("8", "빈 곳", "부산광역시 영도구 2", "{}")):
            cur.execute("insert into accessibility_places (content_id, content_type_id, category, title, title_normalized, "
                        "address, accessibility) values (%s, 12, '관광지', %s, %s, %s, %s)", (cid, title, title, address, access))
    conn.close()
    place_pages._index = None
    page = client.get("/place/7")
    assert page.status_code == 200 and "시험관 휠체어 이용 정보" in page.text
    assert page.headers["content-security-policy"] == place_pages.CONTENT_SECURITY_POLICY
    assert client.get("/place/999").status_code == 404
    region = client.get(f"/region/{quote('부산광역시')}/{quote('영도구')}")
    assert region.status_code == 200 and "시험관" in region.text and "빈 곳" not in region.text
    assert client.get("/region/부산광역시/강남구").status_code == 404
    assert "영도구 1곳" in client.get("/region").text
    locations = [node.text for node in ElementTree.fromstring(client.get("/sitemap.xml").content).iter() if node.tag.endswith("loc")]
    assert any(url.endswith("/place/7") for url in locations) and not any(url.endswith("/place/8") for url in locations)
    assert client.get("/en/place/7").status_code == 200 and client.get("/en/place/999").status_code == 404
    assert "Busan (1)" in client.get("/en/region").text and "시험관" in client.get("/en/region/busan").text
    assert client.get("/en/region/tokyo").status_code == 404
    assert any(url.endswith("/en/place/7") for url in locations)
    manage = client.get("/place/7/manage")
    assert "noindex" in manage.text and "measure=7" in manage.text and "by=facility" in manage.text and "&lt;iframe" in manage.text
    assert manage.headers["x-frame-options"] == "DENY" and manage.headers["cache-control"] == "no-store"
    for path, text in (("/embed/place/7", "아직 몰라요"), ("/en/embed/place/7", "Not measured yet")):
        embed = client.get(path)
        assert embed.status_code == 200 and text in embed.text
        assert "frame-ancestors *" in embed.headers["content-security-policy"] and "x-frame-options" not in embed.headers
    assert client.get("/embed/place/999").headers["x-frame-options"] == "DENY"
    assert client.get("/place/999/manage").status_code == 404
    listed = client.get("/api/v1/places", params={"city": "busan", "category": "관광지"})
    assert listed.json()["data"]["total"] == 1 and listed.json()["data"]["places"][0]["시설상태"]
    assert client.get("/api/v1/places", params={"city": "seoul"}).json()["data"] == {"total": 0, "places": []}
    assert client.get("/api/v1/places", params={"city": "tokyo"}).status_code == 422
    asked = client.get("/report/busan").text
    assert "아직 아무도 재지 않은 곳" in asked and "measure=7" in asked and "by=facility" not in asked and client.get("/report/tokyo").status_code == 404
    assert "/report/busan" in client.get("/report").text and "리워드 없이" in client.get("/report").text
    for _ in range(2):
        usage.add_usage("visit", "place")
    usage.add_usage("fit", "place")
    assert usage.usage_totals(TODAY - timedelta(days=2)) == {"place": {"visit": 2, "fit": 1}}
    print("통과: 실제 DB의 자료로 장소·지역 페이지, 사이트맵, 이용 합계가 만들어집니다.")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("통과: 검색용 페이지와 이용 단계 합계가 정상입니다.")
