"""바뀐 곳만 갱신하는 도구가 기존 정보를 지우지 않는지 확인한다.

TEST_PG_PORT가 있으면 실제 PostgreSQL에서 저장까지 확인한다.
"""
from __future__ import annotations

import os
import sys
from argparse import Namespace
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "scripts"))
PG_PORT = os.environ.get("TEST_PG_PORT", "")
os.environ.update(DATA_KEY="test-key", SUPABASE_PW="local-test")
if PG_PORT:
    os.environ.update(SUPABASE_HOST="127.0.0.1", SUPABASE_PORT=PG_PORT,
                      SUPABASE_USER="postgres", SUPABASE_DB="postgres")

import sync_accessibility as sync  # noqa: E402

apis, db = sync.apis, sync.db


class Reply:
    def __init__(self, rows=None, code="0000", total=None):
        self.rows, self.code, self.total = rows or [], code, total

    def json(self):
        return {"response": {"header": {"resultCode": self.code},
                             "body": {"items": {"item": self.rows} if self.rows else "",
                                      "totalCount": self.total if self.total is not None else len(self.rows)}}}


def place(cid, modified, flag="1", ctype="12"):
    return {"contentid": cid, "contenttypeid": ctype, "title": f"장소{cid}", "addr1": "부산광역시 영도구 1",
            "mapx": "129.0", "mapy": "35.0", "modifiedtime": modified, "showflag": flag}


CHANGED = [place("1", "20261222100000"), place("2", "20261221100000"), place("3", "20261220100000", "0"),
           place("4", "20261220090000", ctype="38"), place("9", "20261101000000")]
DETAIL = {"1": Reply([{"contentid": "1", "restroom": "있음"}]), "2": Reply(code="22")}


def fake_get(url, params, timeout):  # noqa: ARG001
    if url.endswith("areaBasedSyncList2"):
        size, page = params["numOfRows"], params["pageNo"]
        return Reply(CHANGED[(page - 1) * size:page * size], total=len(CHANGED))
    return DETAIL[params["contentId"]]


def test_api_boundary() -> None:
    apis.requests.get = fake_get
    # 두 쪽에 걸쳐 받고, 기준일보다 오래된 곳이 나오면 멈춘다.
    assert [row["id"] for row in apis.changed_places("20261220", page_size=2)] == ["1", "2", "3", "4"]
    assert apis.accessibility_detail("1", strict=True) == {"restroom": "있음"}
    for strict in (True, False):
        try:
            result = apis.accessibility_detail("2", strict=strict)
        except apis.UpstreamError as exc:
            assert strict and "test-key" not in str(exc)
        else:
            assert not strict and result == {}


def test_database() -> None:
    args = Namespace(changed_since="20261220", categories=None, dry_run=False, workers=2)
    conn = db._connect()
    conn.autocommit = True
    cur = conn.cursor()
    sync.apply_schema(conn)
    cur.execute("delete from accessibility_places; delete from accessibility_sync_runs")
    for cid in ("1", "2", "3"):
        cur.execute("insert into accessibility_places (content_id, content_type_id, category, title, title_normalized, accessibility) "
                    "values (%s, 12, '관광지', '옛 이름', '옛이름', '{\"exit\": \"턱 없음\"}')", (cid,))

    assert sync.run_changed(args) == 1, "상세 조회가 하나라도 실패하면 실패로 끝나야 다음에 다시 받는다"
    cur.execute("select content_id, title, accessibility from accessibility_places order by content_id")
    assert cur.fetchall() == [("1", "장소1", {"restroom": "있음"}), ("2", "옛 이름", {"exit": "턱 없음"})]
    try:
        sync.resolve_since(conn, "auto")
    except SystemExit:
        pass
    else:
        raise AssertionError("성공한 기록이 없으면 자동 기준일을 정하지 않아야 합니다")

    DETAIL["2"] = Reply([{"contentid": "2", "parking": "2대"}])
    assert sync.run_changed(args) == 0
    cur.execute("select accessibility from accessibility_places where content_id = '2'")
    assert cur.fetchone()[0] == {"parking": "2대"}
    before = sync.resolve_since(conn, "auto")
    # 일부 지역만 갱신한 기록은 자동 기준일을 앞당기지 않는다.
    cur.execute("insert into accessibility_sync_runs (run_id, started_at, status, requested_scope) values "
                "(gen_random_uuid(), now() + interval '9 days', 'completed', '{\"areas\": [\"서울\"], \"categories\": [\"관광지\"]}')")
    assert sync.resolve_since(conn, "auto") == before

    # 전체 적재도 상세 조회가 실패한 곳의 기존 정보를 비우지 않는다.
    DETAIL["2"] = Reply(code="22")
    sync.list_unique_places = lambda *_: [{"id": "2", "type": "12", "title": "장소2", "_sync_area": "부산", "_sync_category": "관광지"}]
    sync.run_sync(Namespace(areas=None, categories=None, page_size=10, max_items=None, dry_run=False, workers=1, commit_every=1))
    cur.execute("select accessibility from accessibility_places where content_id = '2'")
    assert cur.fetchone()[0] == {"parking": "2대"}
    conn.close()


if __name__ == "__main__":
    test_api_boundary()
    if PG_PORT:
        test_database()
    else:
        print("TEST_PG_PORT가 없어 데이터베이스 확인은 건너뜁니다.")
    print("변경분 갱신 회귀 테스트 통과")
