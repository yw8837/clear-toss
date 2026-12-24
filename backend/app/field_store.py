"""현장 검증 기록의 접수·검수·공개 조회.

저장에 실패하면 접수됐다고 하지 않는다. 직접 재서 보낸 값이 조용히 사라지는 것보다
다시 보내 달라고 하는 편이 낫기 때문이다. 테이블은 sql/002_field_checks.sql로 만든다.
"""
from __future__ import annotations

import re
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

import psycopg2
from psycopg2.extras import Json, RealDictCursor

from . import rewards
from .measurements import STALE_AFTER_DAYS, STANDARD, clean_checked_on, clean_measurements
from .report_store import _db_conn
from .reports import ReportError, _clean_text, validate_photos

CONTRIBUTORS = ("visitor", "surveyor", "facility")
# 앱에서 스스로 고를 수 있는 구분. 조사원 기록은 검수자가 확인한 뒤 바꾼다.
PUBLIC_CONTRIBUTORS = ("visitor", "facility")
# 같은 장소를 여러 번 확인했다면 조사원, 방문자, 시설 순으로 먼저 보여준다.
_PRIORITY = {"surveyor": 0, "visitor": 1, "facility": 2}


def normalize_name(value: str | None) -> str:
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def _area(address: str | None) -> str:
    """동명이인 장소를 가르기 위한 시군구. 주소의 두 번째 낱말이다."""
    parts = (address or "").split()
    return parts[1] if len(parts) > 1 else ""


def build_field_check(
    *, place_name: str, address: str, content_id: str, contributor: str, checked_on: str,
    measurements: str, note: str, photos: list[tuple[str, bytes]], user_key: int | None = None,
    reporter_key: str = "",
) -> dict[str, Any]:
    if contributor not in PUBLIC_CONTRIBUTORS:
        raise ReportError("누가 확인했는지 골라 주세요.")
    clean_id = (content_id or "").strip()
    if clean_id and not (clean_id.isdigit() and len(clean_id) <= 20):
        raise ReportError("장소 번호가 올바르지 않아요.")
    name = _clean_text(place_name, 80, "장소 이름", required=True)
    now = datetime.now(timezone.utc)
    return {
        "id": str(uuid.uuid4()),
        "receipt_no": f"CF-{now:%y%m%d}-{secrets.token_hex(3).upper()}",
        "standard_version": STANDARD["version"],
        "content_id": clean_id or None,
        "place_name": name,
        "place_name_normalized": normalize_name(name),
        "address": _clean_text(address, 160, "주소 또는 지역", required=True),
        "contributor": contributor,
        "checked_on": clean_checked_on(checked_on),
        "measurements": clean_measurements(measurements),
        "note": _clean_text(note, 300, "추가 설명"),
        "photos": validate_photos(photos),
        "user_key": user_key,
        # 형식이 다르면 제보는 받되 사람 구분에는 쓰지 않는다.
        "reporter_key": reporter_key if re.fullmatch(r"[0-9a-f-]{36}", reporter_key or "") else None,
    }


def save_field_check(record: dict[str, Any]) -> dict[str, Any]:
    photos = record["photos"]
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                insert into field_checks
                    (id, receipt_no, standard_version, content_id, place_name, place_name_normalized,
                     address, contributor, checked_on, measurements, note, photo_count, user_key, reporter_key)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    record["id"], record["receipt_no"], record["standard_version"], record["content_id"],
                    record["place_name"], record["place_name_normalized"], record["address"],
                    record["contributor"], record["checked_on"], Json(record["measurements"]),
                    record["note"], len(photos), record["user_key"], record["reporter_key"],
                ),
            )
            for photo in photos:
                cur.execute(
                    "insert into field_check_photos (id, check_id, mime, bytes, sha256, body) "
                    "values (%s, %s, %s, %s, %s, %s)",
                    (str(uuid.uuid4()), record["id"], photo["mime"], photo["bytes"], photo["sha256"],
                     psycopg2.Binary(photo["blob"])),
                )
    finally:
        conn.close()
    return {"receiptNo": record["receipt_no"], "status": "pending",
            "itemCount": len(record["measurements"]), "photosStored": len(photos)}


def find_field_check(receipt_no: str) -> dict[str, Any] | None:
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "select receipt_no, status, place_name, created_at, reviewed_at, reviewer_note, reward_won, reward_paid_at "
                "from field_checks where receipt_no = %s", (receipt_no,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if not row:
        return None
    return {"receiptNo": row[0], "status": row[1], "placeName": row[2],
            "createdAt": row[3].isoformat() if row[3] else None,
            "reviewedAt": row[4].isoformat() if row[4] else None, "reviewerNote": row[5],
            "rewardWon": row[6], "rewardPaid": row[7] is not None}


def approved_checks(places: list[dict[str, Any]], limit: int = 300) -> list[dict[str, Any]]:
    ids = [str(p.get("콘텐츠ID")) for p in places if p.get("콘텐츠ID")]
    names = [normalize_name(p.get("이름")) for p in places if p.get("이름")]
    if not ids and not names:
        return []
    conn = _db_conn()
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                select content_id, place_name_normalized, address, contributor, checked_on,
                       measurements, photo_count, reporter_key, user_key
                from field_checks
                where status = 'approved'
                  and (content_id = any(%s) or place_name_normalized = any(%s))
                order by checked_on desc
                limit %s
                """,
                (ids, names, limit),
            )
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def _matches(place: dict[str, Any], row: dict[str, Any]) -> bool:
    if row.get("content_id") and place.get("콘텐츠ID"):
        return str(row["content_id"]) == str(place["콘텐츠ID"])
    # 이름만 같고 지역이 다른 곳의 값을 붙이면 위험하므로 시군구까지 같아야 한다.
    area = _area(place.get("주소"))
    return bool(area) and area == _area(row.get("address")) and \
        normalize_name(place.get("이름")) == row.get("place_name_normalized")


def _same_person(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return any(left.get(key) and left.get(key) == right.get(key) for key in ("reporter_key", "user_key"))


def _agrees(key: str, left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    return abs(left - right) <= (1 if key.endswith("_step") else 2)


def _latest_per_person(key: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """이 항목을 잰 방문자마다 마지막 기록 하나씩."""
    people: list[dict[str, Any]] = []
    for row in sorted(rows, key=lambda r: r["checked_on"], reverse=True):
        if row["contributor"] == "visitor" and key in (row["measurements"] or {}) \
                and not any(_same_person(row, other) for other in people):
            people.append(row)
    return people


def _cautious(key: str, value: Any, rows: list[dict[str, Any]]) -> Any:
    """방문자 값끼리 조금 다르면 들어가기 더 어려운 쪽을 쓴다. 턱은 높은 값, 폭과 공간은 좁은 값이다."""
    if isinstance(value, bool):
        return value
    values = [row["measurements"][key] for row in _latest_per_person(key, rows)]
    if key.endswith("_step") or key == "ramp_slope":
        return max(values)
    if key.endswith(("_width", "_depth", "_turning", "_space", "_clearance")):
        return min(values)
    return value


def confirmation(key: str, rows: list[dict[str, Any]]) -> str:
    """최근 1년 기록으로 본 확인 정도.

    confirmed: 조사원이 쟀거나 서로 다른 두 사람의 값이 맞음 / conflict: 값이 서로 어긋남 / single: 한 사람만 확인
    시설이 보낸 값은 자기 시설에 유리할 수 있어 사람 수에 넣지 않는다.
    """
    if any(row["contributor"] == "surveyor" and key in (row["measurements"] or {}) for row in rows):
        return "confirmed"
    people = _latest_per_person(key, rows)
    values = [row["measurements"][key] for row in people]
    if any(not _agrees(key, a, b) for i, a in enumerate(values) for b in values[i + 1:]):
        return "conflict"
    # 누군지 구분할 수 없는 기록은 두 번째 사람으로 세지 않는다.
    known = [row for row in people if row.get("reporter_key") or row.get("user_key")]
    return "confirmed" if len(known) >= 2 else "single"


def merge_checks(place: dict[str, Any], rows: list[dict[str, Any]], today: date | None = None) -> None:
    """장소에 승인된 측정값을 항목별로 붙인다. 최근 1년 값을 먼저, 그 안에서 조사원을 먼저 쓴다."""
    today = today or date.today()
    fresh_from = today - timedelta(days=STALE_AFTER_DAYS)
    mine = [row for row in rows if _matches(place, row)]
    if not mine:
        return
    mine.sort(key=lambda r: (r["checked_on"] < fresh_from, _PRIORITY.get(r["contributor"], 9),
                             -r["checked_on"].toordinal()))
    merged: dict[str, dict[str, Any]] = {}
    for row in mine:
        for key, value in (row["measurements"] or {}).items():
            merged.setdefault(key, {
                "값": value, "확인일": row["checked_on"].isoformat(),
                "확인자": row["contributor"], "오래됨": row["checked_on"] < fresh_from,
            })
    fresh = [row for row in mine if row["checked_on"] >= fresh_from]
    for key, entry in merged.items():
        entry["확인정도"] = confirmation(key, fresh)
        if entry["확인자"] == "visitor" and not entry["오래됨"]:
            entry["값"] = _cautious(key, entry["값"], fresh)
    if merged:
        place["실측"] = merged
        place["실측_확인일"] = max(item["확인일"] for item in merged.values())


def attach_field_checks(result: dict[str, Any]) -> dict[str, Any]:
    """추천 결과의 장소에 실측값을 붙인다. 실패해도 추천 결과는 그대로 둔다."""
    places = [p for key in ("추천_관광지", "추천_음식점", "추천_숙박") for p in (result.get(key) or [])]
    if not places:
        return result
    try:
        rows = approved_checks(places)
        for place in places:
            merge_checks(place, rows)
    except Exception:
        pass
    return result


def list_pending(limit: int = 50) -> list[dict[str, Any]]:
    conn = _db_conn()
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("select * from field_checks where status = 'pending' order by created_at limit %s", (limit,))
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def load_photos(receipt_no: str) -> list[tuple[str, bytes]]:
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "select p.mime, p.body from field_check_photos p join field_checks c on c.id = p.check_id "
                "where c.receipt_no = %s order by p.created_at", (receipt_no,),
            )
            return [(mime, bytes(body)) for mime, body in cur.fetchall()]
    finally:
        conn.close()


def reward_history(cur: Any, record: dict[str, Any]) -> dict[str, int]:
    """리워드 상한과 중복을 판단할 때 쓰는 건수. 최근 1년과 이번 달을 본다."""
    cur.execute(
        """
        select count(*) filter (where content_id = %(place)s and checked_on >= current_date - 365),
               count(*) filter (where content_id = %(place)s and (reporter_key = %(person)s or user_key = %(user)s)
                                and checked_on >= current_date - 365),
               count(*) filter (where (reporter_key = %(person)s or user_key = %(user)s)
                                and reviewed_at >= date_trunc('month', now())),
               coalesce(sum(reward_won), 0)
        from field_checks where reward_won > 0
        """,
        {"place": record["content_id"], "person": record["reporter_key"], "user": record["user_key"]},
    )
    place, mine_here, month, spent = cur.fetchone()
    cur.execute(
        "select count(*) from field_check_photos p join field_check_photos q on q.sha256 = p.sha256 "
        "and q.check_id <> p.check_id where p.check_id = %s", (record["id"],),
    )
    return {"place": place, "mine_here": mine_here, "month": month, "spent": int(spent),
            "same_photo": cur.fetchone()[0]}


def reward_check(receipt_no: str) -> str:
    """검수 전에 보는 리워드 판단. 줄 수 있으면 빈 글이다."""
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            record = _reward_record(cur, receipt_no)
            return rewards.reason_not_payable(record, reward_history(cur, record)) if record else "없는 접수 번호예요."
    finally:
        conn.close()


def _reward_record(cur: Any, receipt_no: str) -> dict[str, Any] | None:
    keys = ("id", "contributor", "content_id", "reporter_key", "user_key", "measurements", "photo_count")
    cur.execute(f"select {', '.join(keys)} from field_checks where receipt_no = %s", (receipt_no,))
    row = cur.fetchone()
    return dict(zip(keys, row)) if row else None


def unpaid_rewards() -> list[dict[str, Any]]:
    conn = _db_conn()
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("select receipt_no, place_name, reward_won, reviewed_at from field_checks "
                        "where reward_won > 0 and reward_paid_at is null order by reviewed_at")
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def mark_paid(receipt_no: str) -> bool:
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("update field_checks set reward_paid_at = now() "
                        "where receipt_no = %s and reward_won > 0 and reward_paid_at is null", (receipt_no,))
            return cur.rowcount == 1
    finally:
        conn.close()


def review(receipt_no: str, status: str, note: str = "", contributor: str | None = None) -> bool:
    if status not in ("approved", "rejected") or contributor not in (None, *CONTRIBUTORS):
        raise ValueError("invalid review")
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "update field_checks set status = %s, reviewer_note = %s, reviewed_at = now(), "
                "contributor = coalesce(%s, contributor) where receipt_no = %s and status = 'pending'",
                (status, note[:300], contributor, receipt_no),
            )
            if cur.rowcount != 1:
                return False
            if status == "approved":
                # 동시에 검수해도 예산과 상한을 넘지 않게 한 번에 하나씩 정한다.
                cur.execute("select pg_advisory_xact_lock(hashtext('field_check_rewards'))")
                record = _reward_record(cur, receipt_no)
                if not rewards.reason_not_payable(record, reward_history(cur, record)):
                    cur.execute("update field_checks set reward_won = %s where receipt_no = %s",
                                (rewards.program()["rewardWon"], receipt_no))
            return True
    finally:
        conn.close()
