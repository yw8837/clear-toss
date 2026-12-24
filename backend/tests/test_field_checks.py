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

from app import field_store, main, region_report, rewards  # noqa: E402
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


def test_confirmation() -> None:
    def level(*rows, key="entrance_step"):
        place = {"콘텐츠ID": "100", "이름": "솔향수목원", "주소": "강원특별자치도 강릉시 1"}
        field_store.merge_checks(place, list(rows), TODAY)
        return place["실측"][key]["확인정도"]

    one, two = row(reporter_key="a"), row(reporter_key="b", measurements={"entrance_step": 4.0})
    assert level(one) == "single" and level(one, two) == "confirmed"
    assert level(one, row(reporter_key="b", measurements={"entrance_step": 9.0})) == "conflict"
    # 같은 사람, 구분할 수 없는 사람, 시설, 1년이 지난 기록은 두 번째 사람이 아니다.
    assert level(one, row(reporter_key="a", checked_on=TODAY - timedelta(days=9))) == "single"
    assert level(row(reporter_key="a", user_key=7), row(reporter_key="b", user_key=7)) == "single"
    assert level(one, row()) == "single" and level(one, row(reporter_key="b", contributor="facility")) == "single"
    assert level(one, row(reporter_key="b", checked_on=TODAY - timedelta(days=400))) == "single"
    assert level(row(contributor="surveyor")) == "confirmed"
    # 두 사람 값이 조금 다르면 들어가기 더 어려운 쪽을 보여준다. 같은 사람이 고쳐 보낸 예전 값은 쓰지 않는다.
    place = {"콘텐츠ID": "100", "이름": "솔향수목원", "주소": "강원특별자치도 강릉시 1"}
    field_store.merge_checks(place, [row(reporter_key="a", measurements={"entrance_step": 1.5, "entrance_door_width": 92.0}),
                                     row(reporter_key="b", measurements={"entrance_step": 2.0, "entrance_door_width": 91.0}),
                                     row(reporter_key="b", checked_on=TODAY - timedelta(days=9), measurements={"entrance_step": 9.0})], TODAY)
    assert (place["실측"]["entrance_step"]["값"], place["실측"]["entrance_door_width"]["값"]) == (2.0, 91.0)


def test_new_check_shows_in_kept_results() -> None:
    """추천 결과는 30분 보관하지만 방금 승인한 값은 바로 붙어야 한다."""
    client, key = TestClient(main.app), ("부산", "휠체어", "", "")
    original = field_store.approved_checks
    main._cache_store(key, {"추천_관광지": [{"이름": "가", "콘텐츠ID": "100", "주소": "부산광역시 영도구 1"}] * 2, "교통거점": [1]})
    ask = lambda: client.get("/api/v1/trips/recommend", params={"region": "부산", "needs": "휠체어"}).json()  # noqa: E731
    try:
        field_store.approved_checks = lambda _places: []
        assert "실측" not in ask()["data"]["추천_관광지"][0]
        field_store.approved_checks = lambda _places: [row()]
        second = ask()
        assert second["meta"]["cached"] and second["data"]["추천_관광지"][0]["실측"]["entrance_step"]["값"] == 3.0
        assert "실측" not in main._cache_lookup(key)["추천_관광지"][0]
    finally:
        field_store.approved_checks = original
        main._recommend_cache.clear()


CORE_VALUES = {"parking_accessible": True, "entrance_step": 0, "entrance_door_width": 92, "entrance_ramp": False,
               "elevator": False, "toilet_accessible": True, "toilet_door_width": 91}


def test_reward_rules() -> None:
    record = {"contributor": "visitor", "reporter_key": "a", "content_id": "1", "measurements": CORE_VALUES, "photo_count": 2}
    clean = {"same_photo": 0, "mine_here": 0, "place": 0, "month": 0, "spent": 0}
    os.environ.pop("REPORT_REWARD_WON", None)
    assert rewards.reason_not_payable(record, clean), "금액을 정하지 않으면 리워드가 없어야 합니다"
    os.environ.update(REPORT_REWARD_WON="20000", REPORT_REWARD_BUDGET_WON="40000")
    try:
        assert rewards.reason_not_payable(record, clean) == ""
        # 1층만 쓰는 곳은 엘리베이터를 비워 두라고 안내하므로 비워도 받을 수 있다.
        one_floor = {k: v for k, v in CORE_VALUES.items() if k != "elevator"}
        assert rewards.reason_not_payable({**record, "measurements": one_floor}, clean) == ""
        for change in ({"contributor": "facility"}, {"reporter_key": None}, {"content_id": None}, {"photo_count": 1},
                       {"measurements": {"entrance_step": 0}}):
            assert rewards.reason_not_payable({**record, **change}, clean), change
        for change in ({"same_photo": 1}, {"mine_here": 1}, {"place": 2}, {"month": 10}, {"spent": 20001}):
            assert rewards.reason_not_payable(record, {**clean, **change}), change
    finally:
        os.environ.pop("REPORT_REWARD_WON"), os.environ.pop("REPORT_REWARD_BUDGET_WON")


def test_region_report() -> None:
    def fact(key, state):
        return {"항목": key, "이름": key, "내용": f"{key} 안내", "상태": state}

    base = {"content_id": None, "place_name_normalized": "", "address": "", "photo_count": 2, "contributor": "surveyor"}
    places = [{"콘텐츠ID": str(i), "이름": f"곳{i}<b>", "주소": "부산 영도구", "시설상태": facts} for i, facts in enumerate((
        [fact("exit", "available"), fact("restroom", "available")],  # 턱이 높고 화장실이 없는 곳
        [fact("exit", "available"), fact("elevator", "unknown")],  # 공공데이터와 같은 곳
        [fact("exit", "unavailable")]))]  # 재지 않은 곳
    checks = [{**base, "content_id": "0", "checked_on": TODAY,
               "measurements": {**CORE_VALUES, "entrance_step": 12, "toilet_accessible": False}},
              {**base, "content_id": "1", "checked_on": TODAY, "measurements": {"entrance_step": 0, "elevator": True}}]
    data = region_report.build(places, checks, TODAY)
    assert (data["대상"], data["측정"], data["완료"]) == (3, 2, 1)
    assert (data["비교수"], data["다른수"]) == (3, 2), "뜻이 분명하지 않은 문장은 비교하지 않습니다"
    assert dict(data["항목"])[ITEMS["toilet_door_width"]["label"]] == 1
    assert len(data["장소"][0]["제안"]) == 2 and data["장소"][1]["제안"] == []
    page = region_report.render("부산광역시 영도구", data, TODAY)
    assert "67%" in page and "미확인" in page and "<b>" not in page.replace("&lt;b&gt;", "") and "지어낸" not in page
    # 1년이 지난 값으로는 다르다고 말하지 않는다.
    old = region_report.build(places, [{**checks[0], "checked_on": TODAY - timedelta(days=400)}], TODAY)
    assert old["비교수"] == 0 and old["완료"] == 0 and "비교할 자료 없음" in region_report.render("가", old, TODAY)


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
        for name in ("001_accessibility_places.sql", "002_field_checks.sql", "002_field_checks.sql", "005_field_check_rewards.sql",
                     "005_field_check_rewards.sql", "003_fix_merged_sido.sql"):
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
        "값": 92.0, "확인일": TODAY.isoformat(), "확인자": "surveyor", "오래됨": False, "확인정도": "confirmed"}
    assert client.get(f"/api/v1/field-checks/{receipt}").json()["data"]["status"] == "approved"
    user_store.unlink_user(4242)
    conn = field_store._db_conn()
    with conn, conn.cursor() as cur:
        cur.execute("select user_key from field_checks where receipt_no=%s", (receipt,))
        assert cur.fetchone() == (None,)
        cur.execute("select relrowsecurity from pg_class where relname in ('field_checks','field_check_photos')")
        assert cur.fetchall() == [(True,), (True,)]
    conn.close()
    os.environ.update(REPORT_REWARD_WON="20000", REPORT_REWARD_BUDGET_WON="40000")
    try:
        assert client.get("/api/v1/report-program").json()["data"]["rewardWon"] == 20000

        def report(person: str, place: str, shade: bytes) -> str:
            main._report_times.clear()
            form = {**FORM, "contentId": place, "measurements": json.dumps(CORE_VALUES),
                    "reporterKey": f"00000000-0000-4000-8000-00000000000{person}"}
            photos = [("photos", (f"{n}.png", PNG + shade + bytes([n]), "image/png")) for n in range(2)]
            done = client.post("/api/v1/field-checks", data=form, files=photos)
            assert done.status_code == 200, done.text
            return done.json()["data"]["receiptNo"]

        def won(number: str) -> int:
            assert field_store.review(number, "approved")
            return client.get(f"/api/v1/field-checks/{number}").json()["data"]["rewardWon"]

        first = report("1", "500", b"a")
        assert field_store.reward_check(first) == "" and won(first) == 20000
        assert won(report("1", "500", b"b")) == 0, "같은 사람은 한 곳에서 한 번만 받습니다"
        assert won(report("2", "500", b"a")) == 0, "같은 사진으로는 받을 수 없습니다"
        assert won(report("3", "500", b"c")) == 20000
        assert won(report("4", "501", b"d")) == 0, "예산을 넘기지 않습니다"
        assert len(field_store.unpaid_rewards()) == 2
        assert field_store.mark_paid(first) and not field_store.mark_paid(first)
        assert client.get(f"/api/v1/field-checks/{first}").json()["data"]["rewardPaid"] is True
    finally:
        os.environ.pop("REPORT_REWARD_WON"), os.environ.pop("REPORT_REWARD_BUDGET_WON")
    print("통과: 실제 DB에서 접수·검수·공개·연결 해제가 이어집니다.")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("통과: 현장 검증 기록의 입력·결합·API 경계가 정상입니다.")
