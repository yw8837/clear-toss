"""현장 검증 기록의 입력 검증, 결과 결합, API 경계를 검증한다.

TEST_PG_PORT를 주면 실제 PostgreSQL에서 접수·검수·공개까지 이어서 확인한다.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.environ["WARMUP_ON_START"] = "0"
PG_PORT = os.environ.get("TEST_PG_PORT", "")
if PG_PORT:
    # 실수로 운영 DB에 연결하지 않도록 로컬 주소로 고정한다.
    os.environ.update(SUPABASE_HOST="127.0.0.1", SUPABASE_PORT=PG_PORT, SUPABASE_USER="postgres",
                      SUPABASE_DB="postgres", SUPABASE_PW="local-test")

from fastapi.testclient import TestClient  # noqa: E402

from app import field_store, main  # noqa: E402
from app.measurements import ITEMS, MeasurementError, clean_checked_on, clean_measurements  # noqa: E402

TODAY = date.today()
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
FORM = {
    "placeName": "솔향수목원", "address": "강원특별자치도 강릉시 구정면 1", "contributor": "visitor",
    "checkedOn": TODAY.isoformat(), "contentId": "100",
    "measurements": json.dumps({"entrance_step": 0, "entrance_door_width": 92, "toilet_accessible": True}),
}


def rejects(fn, *args) -> None:
    try:
        fn(*args)
    except MeasurementError:
        return
    raise AssertionError(f"거절해야 합니다: {args}")


def test_measurement_rules() -> None:
    assert clean_measurements('{"entrance_step": 1.55, "elevator": false}') == {"entrance_step": 1.6, "elevator": False}
    for bad in ("", "[]", "{}", "{", '{"unknown": 1}', '{"elevator": 1}', '{"entrance_step": true}',
                '{"entrance_step": "2"}', '{"entrance_step": -1}', '{"entrance_door_width": 9000}',
                '{"entrance_step": NaN}', '{"entrance_step": Infinity}'):
        rejects(clean_measurements, bad)
    assert clean_checked_on("2026-12-01", date(2026, 12, 23)) == "2026-12-01"
    for bad in ("", "2026/12/01", "2026-12-25", "2025-12-01"):
        rejects(clean_checked_on, bad, date(2026, 12, 23))
    assert len({*ITEMS}) == len(field_store.STANDARD["items"])


def row(**over):
    base = {"content_id": "100", "place_name_normalized": "솔향수목원", "address": "강원 강릉시 구정면",
            "contributor": "visitor", "checked_on": TODAY, "measurements": {"entrance_step": 3.0}, "photo_count": 0}
    return {**base, **over}


def test_merge() -> None:
    def merged(place, rows):
        field_store.merge_checks(place, rows, TODAY)
        return place.get("실측")

    place = lambda **o: {"콘텐츠ID": "100", "이름": "솔향 수목원", "주소": "강원특별자치도 강릉시 1", **o}  # noqa: E731
    assert merged(place(), [row()])["entrance_step"]["값"] == 3.0
    assert merged(place(콘텐츠ID="999"), [row()]) is None
    # 번호가 없으면 이름과 시군구가 모두 같아야 한다.
    assert merged(place(콘텐츠ID=""), [row(content_id=None)])
    assert merged(place(콘텐츠ID="", 주소="경기도 용인시 1"), [row(content_id=None)]) is None
    # 조사원 값이 방문자 값보다 먼저다. 다만 1년이 지난 값은 최근 값보다 뒤로 간다.
    surveyor = row(contributor="surveyor", checked_on=TODAY - timedelta(days=30), measurements={"entrance_step": 1.0})
    assert merged(place(), [row(), surveyor])["entrance_step"]["값"] == 1.0
    old = row(contributor="surveyor", checked_on=TODAY - timedelta(days=400), measurements={"entrance_step": 9.0, "elevator": True})
    both = merged(place(), [old, row()])
    assert both["entrance_step"]["값"] == 3.0 and both["elevator"]["오래됨"] is True


def test_api_boundary() -> None:
    client = TestClient(main.app)
    assert client.get("/api/v1/measurement-standard").json()["data"]["version"] == "kr-1"

    original, stored = main.save_field_check, []
    try:
        main.save_field_check = lambda record: stored.append(record) or {"receiptNo": record["receipt_no"], "status": "pending"}
        main._report_times.clear()
        ok = client.post("/api/v1/field-checks", data=FORM, files=[("photos", ("a.png", PNG, "image/png"))])
        assert ok.status_code == 200, ok.text
        assert stored[0]["user_key"] is None and len(stored[0]["photos"]) == 1
        # 조사원이라고 스스로 밝힐 수는 없다.
        assert client.post("/api/v1/field-checks", data={**FORM, "contributor": "surveyor"}).status_code == 422
        assert client.post("/api/v1/field-checks", data={**FORM, "measurements": "{}"}).status_code == 422
        main._report_times.clear()

        def broken(_record):
            raise RuntimeError("db down")

        main.save_field_check = broken
        failed = client.post("/api/v1/field-checks", data=FORM)
        assert failed.status_code == 503 and "db down" not in failed.text
    finally:
        main.save_field_check = original
        main._report_times.clear()
    assert client.get("/api/v1/field-checks/CR-000000-000000").status_code == 422


def test_attach_never_breaks_results() -> None:
    original = field_store.approved_checks
    try:
        def broken(_places):
            raise RuntimeError("table missing")

        field_store.approved_checks = broken
        result = {"추천_관광지": [{"이름": "가", "콘텐츠ID": "1"}]}
        assert field_store.attach_field_checks(result)["추천_관광지"][0] == {"이름": "가", "콘텐츠ID": "1"}
    finally:
        field_store.approved_checks = original


def test_database_round_trip() -> None:
    if not PG_PORT:
        print("건너뜀: TEST_PG_PORT가 없어 실제 DB 왕복은 확인하지 않았습니다.")
        return
    from app import user_store

    conn = field_store._db_conn()
    with conn, conn.cursor() as cur:
        for name in ("001_accessibility_places.sql", "002_field_checks.sql", "002_field_checks.sql", "003_fix_merged_sido.sql"):
            cur.execute((BACKEND / "sql" / name).read_text(encoding="utf-8"))
        cur.execute("delete from field_checks; delete from accessibility_places")
        for cid, addr, sido, sgg in (("1", "전남광주통합특별시 여수시 1", "광주광역시", "여수시"),
                                     ("2", "전남광주통합특별시 동구 1", "광주광역시", "동구")):
            cur.execute("insert into accessibility_places (content_id, content_type_id, category, title, title_normalized, "
                        "address, sido, sigungu, longitude, latitude, source_fetched_at) "
                        "values (%s, 12, '관광지', '곳', '곳', %s, %s, %s, 127, 34, now())", (cid, addr, sido, sgg))
        import db
        conn.commit()
        assert [p["id"] for p in db.region_accessibility_places("전라남도", "여수시", "관광지")] == ["1"]
        assert [p["id"] for p in db.region_accessibility_places("광주광역시", "동구", "관광지")] == ["2"]
        cur.execute((BACKEND / "sql" / "003_fix_merged_sido.sql").read_text(encoding="utf-8"))
        cur.execute("select content_id, sido from accessibility_places order by content_id")
        assert cur.fetchall() == [("1", "전라남도"), ("2", "광주광역시")]
    conn.close()

    session = user_store.create_session(4242)
    client = TestClient(main.app)
    main._report_times.clear()
    sent = client.post("/api/v1/field-checks", data=FORM, files=[("photos", ("a.png", PNG, "image/png"))],
                       headers={"Authorization": f"Bearer {session['token']}"})
    assert sent.status_code == 200, sent.text
    receipt = sent.json()["data"]["receiptNo"]
    result = lambda: field_store.attach_field_checks(  # noqa: E731
        {"추천_관광지": [{"콘텐츠ID": "100", "이름": "솔향수목원", "주소": "강원특별자치도 강릉시 1"}]})["추천_관광지"][0]
    assert "실측" not in result(), "검수 전 값이 공개되면 안 됩니다"
    assert [r["receipt_no"] for r in field_store.list_pending()] == [receipt]
    assert field_store.load_photos(receipt) == [("image/png", PNG)]
    assert field_store.review(receipt, "approved", contributor="surveyor")
    assert not field_store.review(receipt, "rejected"), "끝난 검수는 다시 바꾸지 않습니다"
    assert result()["실측"]["entrance_door_width"] == {
        "값": 92.0, "확인일": TODAY.isoformat(), "확인자": "surveyor", "오래됨": False}
    assert client.get(f"/api/v1/field-checks/{receipt}").json()["data"]["status"] == "approved"
    user_store.unlink_user(4242)
    conn = field_store._db_conn()
    with conn, conn.cursor() as cur:
        cur.execute("select user_key from field_checks where receipt_no=%s", (receipt,))
        assert cur.fetchone() == (None,)
        cur.execute("select relrowsecurity from pg_class where relname in ('field_checks','field_check_photos')")
        assert cur.fetchall() == [(True,), (True,)]
    conn.close()
    print("통과: 실제 DB에서 접수·검수·공개·연결 해제가 이어집니다.")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("통과: 현장 검증 기록의 입력·결합·API 경계가 정상입니다.")
