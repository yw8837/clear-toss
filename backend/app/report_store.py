"""제보 저장소.

Supabase가 설정되어 있으면 DB와 비공개 스토리지에 저장하고,
설정되지 않았거나 일시적으로 실패하면 로컬 파일에 접수 기록만 남긴다.
어느 경우에도 사용자는 접수 번호를 받고, 제보가 유실되지 않는다.
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from pathlib import Path
from typing import Any

try:  # psycopg2는 배포 환경에만 존재할 수 있다.
    import psycopg2
    from psycopg2.extras import Json
except Exception:  # pragma: no cover - 로컬 개발 편의
    psycopg2 = None
    Json = None

import requests

FALLBACK_DIR = Path(os.getenv("REPORT_FALLBACK_DIR", "/tmp/clearroute-reports"))
STORAGE_BUCKET = os.getenv("SUPABASE_REPORT_BUCKET", "reports")

_fallback_lock = threading.Lock()


def _db_conn():
    if psycopg2 is None:
        raise RuntimeError("psycopg2 unavailable")
    password = os.getenv("SUPABASE_PW", "").strip()
    if not password:
        raise RuntimeError("SUPABASE_PW is not configured")
    return psycopg2.connect(
        host=os.getenv("SUPABASE_HOST", "aws-1-ap-northeast-2.pooler.supabase.com").strip(),
        port=int(os.getenv("SUPABASE_PORT", "5432").strip() or 5432),
        user=os.getenv("SUPABASE_USER", "postgres.xeygfowktwmfnydghorl").strip(),
        password=password,
        dbname=os.getenv("SUPABASE_DB", "postgres").strip(),
        connect_timeout=10,
    )


def _upload_photos(photos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Supabase Storage 비공개 버킷에 업로드하고 경로 메타만 돌려준다."""
    base = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_KEY", "").strip()
    stored: list[dict[str, Any]] = []
    if not (base and key):
        # 스토리지 미설정: 사진은 저장하지 않고 메타데이터만 남긴다.
        for photo in photos:
            stored.append(
                {
                    "path": None,
                    "mime": photo["mime"],
                    "bytes": photo["bytes"],
                    "sha256": photo["sha256"],
                    "stored": False,
                }
            )
        return stored

    for photo in photos:
        path = f"pending/{photo['object_name']}"
        try:
            response = requests.post(
                f"{base}/storage/v1/object/{STORAGE_BUCKET}/{path}",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": photo["mime"],
                    "x-upsert": "true",
                },
                data=photo["blob"],
                timeout=20,
            )
            ok = response.status_code < 300
        except Exception:
            ok = False
        stored.append(
            {
                "path": path if ok else None,
                "mime": photo["mime"],
                "bytes": photo["bytes"],
                "sha256": photo["sha256"],
                "stored": ok,
            }
        )
    return stored


def _write_fallback(record: dict[str, Any], photo_meta: list[dict[str, Any]]) -> None:
    with _fallback_lock:
        FALLBACK_DIR.mkdir(parents=True, exist_ok=True)
        payload = {k: v for k, v in record.items() if k != "photos"}
        payload["photos"] = photo_meta
        target = FALLBACK_DIR / f"{record['receipt_no']}.json"
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def save_report(record: dict[str, Any]) -> dict[str, Any]:
    """제보를 저장하고 접수 결과를 돌려준다. 저장 실패해도 접수는 성립한다."""
    photo_meta = _upload_photos(record.get("photos", []))
    persisted = False

    try:
        conn = _db_conn()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    """
                    create table if not exists access_reports (
                        id uuid primary key,
                        receipt_no text unique not null,
                        status text not null default 'pending',
                        place_name text not null,
                        address text not null,
                        needs jsonb not null,
                        facilities jsonb not null,
                        note text,
                        photos jsonb not null default '[]'::jsonb,
                        created_at timestamptz not null default now(),
                        reviewed_at timestamptz,
                        reviewer_note text
                    )
                    """
                )
                cur.execute(
                    """
                    create table if not exists access_report_photos (
                        id uuid primary key,
                        report_id uuid not null references access_reports(id) on delete cascade,
                        mime text not null,
                        bytes integer not null,
                        sha256 text not null,
                        body bytea not null,
                        created_at timestamptz not null default now()
                    )
                    """
                )
                cur.execute(
                    """
                    insert into access_reports
                        (id, receipt_no, status, place_name, address, needs, facilities, note, photos, created_at)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        record["id"],
                        record["receipt_no"],
                        record["status"],
                        record["place_name"],
                        record["address"],
                        Json(record["needs"]),
                        Json(record["facilities"]),
                        record["note"],
                        Json(photo_meta),
                        record["created_at"],
                    ),
                )
                # Storage API 키가 없거나 업로드에 실패해도 사진 자체는 PostgreSQL에 보관한다.
                # 검수 담당자만 DB에서 열어볼 수 있도록 공개 URL을 만들지 않는다.
                for index, (photo, meta) in enumerate(zip(record.get("photos", []), photo_meta), start=1):
                    if meta.get("stored"):
                        continue
                    cur.execute(
                        """
                        insert into access_report_photos
                            (id, report_id, mime, bytes, sha256, body)
                        values (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            str(uuid.uuid4()),
                            record["id"],
                            photo["mime"],
                            photo["bytes"],
                            photo["sha256"],
                            psycopg2.Binary(photo["blob"]),
                        ),
                    )
                    meta["stored"] = True
                    meta["path"] = f"database:{record['id']}/{index}"
                # 사진 저장 결과가 반영된 메타데이터로 갱신한다.
                cur.execute(
                    "update access_reports set photos=%s where id=%s",
                    (Json(photo_meta), record["id"]),
                )
            persisted = True
        finally:
            conn.close()
    except Exception:
        persisted = False

    if not persisted:
        _write_fallback(record, photo_meta)

    return {
        "receiptNo": record["receipt_no"],
        "status": record["status"],
        "photosStored": sum(1 for item in photo_meta if item["stored"]),
        "photosSubmitted": len(photo_meta),
        "persisted": persisted,
    }


def find_report(receipt_no: str) -> dict[str, Any] | None:
    """접수 번호로 처리 상태를 조회한다."""
    try:
        conn = _db_conn()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    "select receipt_no, status, place_name, created_at, reviewed_at, reviewer_note "
                    "from access_reports where receipt_no = %s",
                    (receipt_no,),
                )
                row = cur.fetchone()
        finally:
            conn.close()
        if row:
            return {
                "receiptNo": row[0],
                "status": row[1],
                "placeName": row[2],
                "createdAt": row[3].isoformat() if row[3] else None,
                "reviewedAt": row[4].isoformat() if row[4] else None,
                "reviewerNote": row[5],
            }
    except Exception:
        pass

    target = FALLBACK_DIR / f"{receipt_no}.json"
    if target.exists():
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            return {
                "receiptNo": data["receipt_no"],
                "status": data.get("status", "pending"),
                "placeName": data.get("place_name"),
                "createdAt": data.get("created_at"),
                "reviewedAt": None,
                "reviewerNote": None,
            }
        except Exception:
            return None
    return None
