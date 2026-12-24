"""토스 계정 연결 세션과 저장 여행을 관리하는 PostgreSQL 저장소.

개인 이름·전화번호·이메일은 저장하지 않는다. 앱별 Toss userKey와 내부 세션,
사용자가 직접 저장한 여행 정보만 보관한다.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import psycopg2
from psycopg2.extras import Json, RealDictCursor


CONN = dict(
    host=os.environ.get("SUPABASE_HOST", "aws-1-ap-northeast-2.pooler.supabase.com").strip(),
    port=int(os.environ.get("SUPABASE_PORT", "5432").strip() or 5432),
    user=os.environ.get("SUPABASE_USER", "postgres.xeygfowktwmfnydghorl").strip(),
    password=os.environ.get("SUPABASE_PW", "").strip(),
    dbname=os.environ.get("SUPABASE_DB", "postgres").strip(),
)
SESSION_TTL_DAYS = max(1, min(365, int(os.environ.get("SESSION_TTL_DAYS", "90"))))
MAX_SAVED_TRIPS = 20
_schema_ready = False


class UserStoreError(RuntimeError):
    """사용자 저장소 처리 실패."""


class SavedTripLimitError(UserStoreError):
    """저장 가능한 여행 개수 초과."""


def _connect():
    if not CONN["password"]:
        raise UserStoreError("SUPABASE_PW is not configured")
    return psycopg2.connect(**CONN, connect_timeout=10)


def _ensure_schema(conn) -> None:
    global _schema_ready
    if _schema_ready:
        return
    with conn.cursor() as cur:
        cur.execute(
            """
            create table if not exists app_users (
                user_key bigint primary key,
                created_at timestamptz not null default now(),
                updated_at timestamptz not null default now(),
                unlinked_at timestamptz null
            );

            create table if not exists app_sessions (
                token_hash text primary key,
                user_key bigint not null references app_users(user_key) on delete cascade,
                expires_at timestamptz not null,
                created_at timestamptz not null default now(),
                last_seen_at timestamptz not null default now()
            );
            create index if not exists app_sessions_user_key_idx
                on app_sessions(user_key);
            create index if not exists app_sessions_expires_at_idx
                on app_sessions(expires_at);

            create table if not exists saved_trips (
                id uuid primary key,
                user_key bigint not null references app_users(user_key) on delete cascade,
                request_payload jsonb not null,
                result_payload jsonb not null,
                weather_signature text not null default '',
                place_signature text not null default '',
                weather_alert_enabled boolean not null default false,
                place_alert_enabled boolean not null default false,
                notification_agreed boolean not null default false,
                last_checked_at timestamptz null,
                last_notified_at timestamptz null,
                last_weather_notified_signature text not null default '',
                last_place_notified_signature text not null default '',
                created_at timestamptz not null default now(),
                updated_at timestamptz not null default now(),
                unique(user_key, id)
            );
            create index if not exists saved_trips_user_key_created_idx
                on saved_trips(user_key, created_at desc);
            create index if not exists saved_trips_alert_due_idx
                on saved_trips(weather_alert_enabled, place_alert_enabled, last_checked_at);
            """
        )
    conn.commit()
    _schema_ready = True


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_key: int) -> dict[str, Any]:
    if not isinstance(user_key, int) or user_key <= 0:
        raise UserStoreError("invalid user key")
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                insert into app_users(user_key, updated_at, unlinked_at)
                values (%s, now(), null)
                on conflict (user_key) do update set updated_at=now(), unlinked_at=null
                """,
                (user_key,),
            )
            cur.execute(
                """
                insert into app_sessions(token_hash, user_key, expires_at)
                values (%s, %s, %s)
                """,
                (_token_hash(token), user_key, expires_at),
            )
            cur.execute("delete from app_sessions where expires_at <= now()")
        conn.commit()
        conn.close()
        return {"token": token, "expiresAt": expires_at.isoformat()}
    except UserStoreError:
        raise
    except Exception as exc:
        raise UserStoreError("session storage unavailable") from exc


def session_user(token: str, *, touch: bool = True) -> int | None:
    if not token or len(token) > 256:
        return None
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                select s.user_key
                from app_sessions s
                join app_users u on u.user_key=s.user_key
                where s.token_hash=%s and s.expires_at>now() and u.unlinked_at is null
                """,
                (_token_hash(token),),
            )
            row = cur.fetchone()
            if row and touch:
                cur.execute(
                    "update app_sessions set last_seen_at=now() where token_hash=%s",
                    (_token_hash(token),),
                )
        conn.commit()
        conn.close()
        return int(row[0]) if row else None
    except Exception:
        return None


def revoke_session(token: str) -> None:
    if not token or len(token) > 256:
        return
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute("delete from app_sessions where token_hash=%s", (_token_hash(token),))
        conn.commit()
        conn.close()
    except Exception:
        return


def unlink_user(user_key: int) -> None:
    """토스에서 연결을 끊으면 세션과 저장 여행을 삭제하고 현장 기록과의 연결을 지운다."""
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute("delete from saved_trips where user_key=%s", (user_key,))
            cur.execute("delete from app_sessions where user_key=%s", (user_key,))
            # 현장 기록은 장소 정보로 남기되 누가 보냈는지는 지운다.
            cur.execute("select to_regclass('field_checks')")
            if (cur.fetchone() or [None])[0]:
                cur.execute("update field_checks set user_key=null where user_key=%s", (user_key,))
            cur.execute(
                "update app_users set unlinked_at=now(), updated_at=now() where user_key=%s",
                (user_key,),
            )
        conn.commit()
        conn.close()
    except Exception as exc:
        raise UserStoreError("unlink failed") from exc


def _row_to_saved(row: dict[str, Any]) -> dict[str, Any]:
    request_payload = row.get("request_payload") or {}
    result_payload = row.get("result_payload") or {}
    return {
        "id": str(row["id"]),
        "createdAt": row["created_at"].isoformat(),
        "updatedAt": row["updated_at"].isoformat(),
        "request": request_payload if isinstance(request_payload, dict) else json.loads(request_payload),
        "result": result_payload if isinstance(result_payload, dict) else json.loads(result_payload),
        "alerts": {
            "weather": bool(row.get("weather_alert_enabled")),
            "place": bool(row.get("place_alert_enabled")),
            "agreed": bool(row.get("notification_agreed")),
        },
    }


def list_saved_trips(user_key: int) -> list[dict[str, Any]]:
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                select id, request_payload, result_payload,
                       weather_alert_enabled, place_alert_enabled, notification_agreed,
                       created_at, updated_at
                from saved_trips
                where user_key=%s
                order by created_at desc
                limit %s
                """,
                (user_key, MAX_SAVED_TRIPS),
            )
            rows = cur.fetchall()
        conn.close()
        return [_row_to_saved(dict(row)) for row in rows]
    except Exception as exc:
        raise UserStoreError("saved trips unavailable") from exc


def save_trip(
    user_key: int,
    request_payload: dict[str, Any],
    result_payload: dict[str, Any],
    *,
    trip_id: str | None = None,
    weather_signature: str = "",
    place_signature: str = "",
    weather_alert: bool = False,
    place_alert: bool = False,
    notification_agreed: bool = False,
) -> dict[str, Any]:
    identifier = trip_id or str(uuid4())
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("select count(*) as count from saved_trips where user_key=%s", (user_key,))
            count = int(cur.fetchone()["count"])
            cur.execute(
                "select 1 from saved_trips where user_key=%s and id=%s::uuid",
                (user_key, identifier),
            )
            exists = cur.fetchone() is not None
            if count >= MAX_SAVED_TRIPS and not exists:
                raise SavedTripLimitError("saved trip limit exceeded")
            cur.execute(
                """
                insert into saved_trips(
                    id, user_key, request_payload, result_payload,
                    weather_signature, place_signature,
                    weather_alert_enabled, place_alert_enabled, notification_agreed
                ) values (%s::uuid, %s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (id) do update set
                    request_payload=excluded.request_payload,
                    result_payload=excluded.result_payload,
                    weather_signature=excluded.weather_signature,
                    place_signature=excluded.place_signature,
                    weather_alert_enabled=excluded.weather_alert_enabled,
                    place_alert_enabled=excluded.place_alert_enabled,
                    notification_agreed=excluded.notification_agreed,
                    updated_at=now()
                where saved_trips.user_key=excluded.user_key
                returning id, request_payload, result_payload,
                          weather_alert_enabled, place_alert_enabled, notification_agreed,
                          created_at, updated_at
                """,
                (
                    identifier,
                    user_key,
                    Json(request_payload),
                    Json(result_payload),
                    weather_signature,
                    place_signature,
                    weather_alert,
                    place_alert,
                    notification_agreed,
                ),
            )
            row = cur.fetchone()
        conn.commit()
        conn.close()
        if row is None:
            raise UserStoreError("saved trip owner mismatch")
        return _row_to_saved(dict(row))
    except SavedTripLimitError:
        raise
    except Exception as exc:
        raise UserStoreError("save failed") from exc


def delete_saved_trip(user_key: int, trip_id: str) -> bool:
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                "delete from saved_trips where user_key=%s and id=%s::uuid",
                (user_key, trip_id),
            )
            deleted = cur.rowcount > 0
        conn.commit()
        conn.close()
        return deleted
    except Exception as exc:
        raise UserStoreError("delete failed") from exc


def update_alerts(
    user_key: int,
    trip_id: str,
    *,
    weather_alert: bool,
    place_alert: bool,
    notification_agreed: bool,
) -> dict[str, Any] | None:
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                update saved_trips
                set weather_alert_enabled=%s,
                    place_alert_enabled=%s,
                    notification_agreed=%s,
                    updated_at=now()
                where user_key=%s and id=%s::uuid
                returning id, request_payload, result_payload,
                          weather_alert_enabled, place_alert_enabled, notification_agreed,
                          created_at, updated_at
                """,
                (weather_alert, place_alert, notification_agreed, user_key, trip_id),
            )
            row = cur.fetchone()
        conn.commit()
        conn.close()
        return _row_to_saved(dict(row)) if row else None
    except Exception as exc:
        raise UserStoreError("alert update failed") from exc


def list_alert_subscriptions(limit: int = 500) -> list[dict[str, Any]]:
    """알림 동의가 있고 날씨·정보 알림 중 하나 이상 켜진 저장을 읽는다."""
    safe_limit = max(1, min(2500, int(limit)))
    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                select id, user_key, request_payload, result_payload,
                       weather_signature, place_signature,
                       weather_alert_enabled, place_alert_enabled,
                       notification_agreed, last_checked_at, last_notified_at,
                       last_weather_notified_signature,
                       last_place_notified_signature
                from saved_trips
                where notification_agreed=true
                  and (weather_alert_enabled=true or place_alert_enabled=true)
                order by coalesce(last_checked_at, to_timestamp(0)) asc
                limit %s
                """,
                (safe_limit,),
            )
            rows = [dict(row) for row in cur.fetchall()]
        conn.close()
        return rows
    except Exception as exc:
        raise UserStoreError("alert subscriptions unavailable") from exc


def mark_alert_check(
    user_key: int,
    trip_id: str,
    *,
    result_payload: dict[str, Any] | None = None,
    weather_signature_value: str | None = None,
    place_signature_value: str | None = None,
    weather_notified: bool = False,
    place_notified: bool = False,
) -> None:
    """점검 시각과 성공적으로 처리한 새 기준선을 원자적으로 갱신한다."""
    assignments = ["last_checked_at=now()", "updated_at=now()"]
    params: list[Any] = []
    if result_payload is not None:
        assignments.append("result_payload=%s")
        params.append(Json(result_payload))
    if weather_signature_value is not None:
        assignments.append("weather_signature=%s")
        params.append(weather_signature_value)
    if place_signature_value is not None:
        assignments.append("place_signature=%s")
        params.append(place_signature_value)
    if weather_notified:
        assignments.append("last_weather_notified_signature=%s")
        params.append(weather_signature_value or "")
        assignments.append("last_notified_at=now()")
    if place_notified:
        assignments.append("last_place_notified_signature=%s")
        params.append(place_signature_value or "")
        if not weather_notified:
            assignments.append("last_notified_at=now()")
    params.extend([user_key, trip_id])

    try:
        conn = _connect()
        _ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute(
                f"update saved_trips set {', '.join(assignments)} "
                "where user_key=%s and id=%s::uuid",
                tuple(params),
            )
        conn.commit()
        conn.close()
    except Exception as exc:
        raise UserStoreError("alert check update failed") from exc
