"""현장 검증 기록의 접수·검수·공개 조회.

저장에 실패하면 접수됐다고 하지 않는다. 직접 재서 보낸 값이 조용히 사라지는 것보다
다시 보내 달라고 하는 편이 낫기 때문이다. 테이블은 sql/002_field_checks.sql로 만든다.
"""
from __future__ import annotations

import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

import psycopg2
from psycopg2.extras import Json, RealDictCursor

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
                     address, contributor, checked_on, measurements, note, photo_count, user_key)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    record["id"], record["receipt_no"], record["standard_version"], record["content_id"],
                    record["place_name"], record["place_name_normalized"], record["address"],
                    record["contributor"], record["checked_on"], Json(record["measurements"]),
                    record["note"], len(photos), record["user_key"],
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
                "select receipt_no, status, place_name, created_at, reviewed_at, reviewer_note "
                "from field_checks where receipt_no = %s", (receipt_no,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if not row:
        return None
    return {"receiptNo": row[0], "status": row[1], "placeName": row[2],
            "createdAt": row[3].isoformat() if row[3] else None,
            "reviewedAt": row[4].isoformat() if row[4] else None, "reviewerNote": row[5]}


def approved_checks(places: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
                       measurements, photo_count
                from field_checks
                where status = 'approved'
                  and (content_id = any(%s) or place_name_normalized = any(%s))
                order by checked_on desc
                limit 300
                """,
                (ids, names),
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
            return cur.rowcount == 1
    finally:
        conn.close()
