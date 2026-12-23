#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한국관광공사 무장애 여행정보를 Supabase에 수동 적재한다.

이 프로그램은 앱 요청 중에 공공 API를 반복 호출하지 않도록, 필요한 사람이 필요할
때 실행하는 데이터 갱신 도구다. 매일 바뀐 곳만 받는 자동 실행은
.github/workflows/sync-accessibility.yml이 맡는다.

기본 사용법
-----------
python scripts/sync_accessibility.py --apply-schema
python scripts/sync_accessibility.py

특정 범위만 갱신
----------------
python scripts/sync_accessibility.py --areas 서울,부산 --categories 관광지,문화시설

모든 제공 유형까지 넓혀 적재
----------------------------
python scripts/sync_accessibility.py --categories 관광지,문화시설,행사,여행코스,레포츠,숙박,쇼핑,음식점

바뀐 곳만 갱신 (매일 자동 실행용)
----------------------------------
python scripts/sync_accessibility.py --changed-since auto
python scripts/sync_accessibility.py --changed-since 20261201

갱신 전 목록만 확인
--------------------
python scripts/sync_accessibility.py --areas 서울 --dry-run

환경변수
--------
DATA_KEY       한국관광공사 API 키
SUPABASE_PW    Supabase PostgreSQL 비밀번호
SUPABASE_HOST  선택, 기본값은 프로젝트의 Supabase pooler
SUPABASE_PORT  선택, 기본값 5432
SUPABASE_USER  선택, 기본값 postgres.<project-ref>
SUPABASE_DB    선택, 기본값 postgres

설계 원칙
---------
* content_id를 기본키로 사용해 같은 장소를 여러 번 넣지 않는다.
* 한 장소의 상세 접근성은 없더라도 목록은 보관한다. 앱에서는 '미검증'으로 판단한다.
* 중간에 멈춰도 다시 실행하면 upsert로 이어서 갱신할 수 있다.
* 실패한 장소는 기록만 남기고 전체 갱신을 중단하지 않는다. 이미 가진 정보도 지우지 않는다.
* API 키·DB 비밀번호는 코드·로그·Git에 절대 기록하지 않는다.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
import time
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

# backend/scripts/sync_accessibility.py 기준으로 legacy 모듈을 불러온다.
BACKEND = Path(__file__).resolve().parents[1]
LEGACY = BACKEND / "legacy"
sys.path.insert(0, str(LEGACY))

import apis  # noqa: E402
import db  # noqa: E402
import regions  # noqa: E402

SCHEMA_PATH = BACKEND / "sql" / "001_accessibility_places.sql"

# 중복 키(서울특별시/서울)를 제거한 실제 광역권 목록이다.
DEFAULT_AREAS = [
    "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
    "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주",
]
# 현재 앱 결과 화면이 쓰는 관광지·음식점·숙박과, 특정 목적지 검색에 필요한 문화시설을
# 기본으로 적재한다. 행사·여행코스·레포츠·쇼핑도 필요해지면 --categories로 명시해
# 같은 도구에서 추가 적재할 수 있다.
DEFAULT_CATEGORIES = ["관광지", "문화시설", "음식점", "숙박"]

def log(message: str) -> None:
    """비밀값 없이 사람이 이해할 수 있는 진행 메시지만 남긴다."""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def normalize_text(value: str | None) -> str:
    """이름 비교용: 공백·기호·대소문자 차이를 없앤다."""
    return "".join(ch for ch in (value or "").lower().strip() if ch.isalnum())


def split_address(address: str | None, fallback_area: str) -> tuple[str, str]:
    """주소에서 표준 시도와 시군구를 뽑는다.

    '전남광주통합특별시'는 시군구를 보고 옛 광주와 전남 중 어디인지 정한다.
    """
    raw = (address or "").strip()
    parts = raw.split()
    first = parts[0] if parts else ""

    sido = regions.normalize_sido(first, raw)
    if sido not in regions.SIGUNGU:
        sido = regions.normalize_sido(fallback_area) or first
    sigungu = parts[1] if len(parts) > 1 else ""
    return sido, sigungu


def require_env() -> None:
    missing = [name for name in ("DATA_KEY", "SUPABASE_PW") if not os.environ.get(name, "").strip()]
    if missing:
        raise SystemExit(
            "필수 환경변수가 없습니다: " + ", ".join(missing) +
            "\n.env를 설정한 뒤 다시 실행하세요. 실제 값은 문서·터미널 공유 화면에 표시하지 마세요."
        )


def apply_schema(conn) -> None:
    """필요한 테이블·인덱스를 한 번에 만든다. 이미 있으면 안전하게 넘어간다."""
    if not SCHEMA_PATH.exists():
        raise RuntimeError(f"스키마 파일을 찾지 못했습니다: {SCHEMA_PATH}")
    with conn.cursor() as cur:
        cur.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
    log("Supabase 스키마 준비 완료")


def iter_listed_places(area: str, category: str, page_size: int, max_items: int | None) -> Iterable[dict[str, Any]]:
    """한 지역·유형의 목록을 API 페이지 끝까지 가져온다."""
    page = 1
    emitted = 0
    while True:
        rows, total = apis.search_places(area, category, rows=page_size, page=page)
        if not rows:
            break
        for row in rows:
            if row.get("id"):
                yield row
                emitted += 1
                if max_items and emitted >= max_items:
                    return
        if emitted >= total or len(rows) < page_size:
            break
        page += 1
        # 목록 API도 무한정 밀어 넣지 않는다.
        time.sleep(0.08)


def list_unique_places(areas: list[str], categories: list[str], page_size: int, max_items: int | None) -> list[dict[str, Any]]:
    """지역·유형별 목록을 모아 content_id 기준으로 중복을 제거한다."""
    all_rows: dict[str, dict[str, Any]] = {}
    per_scope: Counter[str] = Counter()

    for area in areas:
        for category in categories:
            before = len(all_rows)
            for row in iter_listed_places(area, category, page_size, max_items):
                row["_sync_area"] = area
                row["_sync_category"] = category
                all_rows.setdefault(str(row["id"]), row)
            per_scope[f"{area}/{category}"] = len(all_rows) - before
            log(f"목록 {area}/{category}: 신규 {per_scope[f'{area}/{category}']}곳, 누적 {len(all_rows)}곳")

    return list(all_rows.values())


def fetch_detail(row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], str | None]:
    """한 장소의 상세 접근성을 가져온다. 실패해도 목록 행은 반환한다."""
    try:
        detail = apis.accessibility_detail(str(row["id"]), strict=True)
        return row, detail, None
    except Exception as exc:  # noqa: BLE001
        # 예외 자체는 로그에만 쓰고 비밀값·전체 응답 본문은 남기지 않는다.
        return row, {}, type(exc).__name__


def detail_rows(rows: list[dict[str, Any]], workers: int) -> Iterable[tuple[dict[str, Any], dict[str, Any], str | None]]:
    """상세 조회는 보수적으로 병렬 실행한다. 값이 크면 공공 API를 다시 불안정하게 만든다."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        for result in executor.map(fetch_detail, rows):
            yield result


def start_run(conn, areas: list[str], categories: list[str]) -> uuid.UUID:
    run_id = uuid.uuid4()
    with conn.cursor() as cur:
        cur.execute(
            """
            insert into accessibility_sync_runs (run_id, status, requested_scope)
            values (%s, 'running', %s::jsonb)
            """,
            (str(run_id), json.dumps({"areas": areas, "categories": categories}, ensure_ascii=False)),
        )
    conn.commit()
    return run_id


def finish_run(conn, run_id: uuid.UUID, status: str, stats: Counter[str], error_message: str | None = None) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            update accessibility_sync_runs
            set completed_at = now(), status = %s,
                listed_count = %s, detailed_count = %s, upserted_count = %s,
                skipped_count = %s, failed_count = %s, error_message = %s
            where run_id = %s
            """,
            (
                status, stats["listed"], stats["detailed"], stats["upserted"],
                stats["skipped"], stats["failed"], error_message, str(run_id),
            ),
        )
    conn.commit()


def resolve_since(conn, value: str) -> str:
    """'auto'면 마지막으로 성공한 갱신의 하루 전부터 다시 본다. 날짜 경계에서 놓치지 않기 위해서다."""
    if value != "auto":
        return datetime.strptime(value, "%Y%m%d").strftime("%Y%m%d")
    with conn.cursor() as cur:
        # 일부 지역이나 유형만 갱신한 기록은 기준으로 삼지 않는다. 나머지 변경을 놓치기 때문이다.
        cur.execute(
            """
            select max(started_at) from accessibility_sync_runs
            where status = 'completed'
              and jsonb_array_length(requested_scope->'areas') in (0, %s)
              and requested_scope->'categories' @> %s::jsonb
            """,
            (len(DEFAULT_AREAS), json.dumps(DEFAULT_CATEGORIES, ensure_ascii=False)),
        )
        last = cur.fetchone()[0]
    if last is None:
        raise SystemExit("성공한 갱신 기록이 없습니다. 먼저 옵션 없이 전체 적재를 한 번 실행하세요.")
    kst = timezone(timedelta(hours=9))
    return (last.astimezone(kst) - timedelta(days=1)).strftime("%Y%m%d")


def run_changed(args: argparse.Namespace) -> int:
    """바뀐 장소만 다시 받는다. 하나라도 실패하면 다음 실행이 같은 기간을 다시 본다."""
    require_env()
    names = {apis.CTYPE[name]: name for name in (args.categories or DEFAULT_CATEGORIES)}
    conn = db._connect()
    run_id: uuid.UUID | None = None
    stats: Counter[str] = Counter()
    try:
        if not args.dry_run:
            apply_schema(conn)
        since = resolve_since(conn, args.changed_since)
        changed = [row for row in apis.changed_places(since) if row["id"] and int(row["type"] or 0) in names]
        hidden = [str(row["id"]) for row in changed if row["hidden"]]
        shown = [row for row in changed if not row["hidden"]]
        for row in shown:
            row["_sync_category"] = names[int(row["type"])]
        stats["listed"] = len(changed)
        log(f"{since} 이후 바뀐 곳: 갱신 {len(shown)}곳, 공개 중단 {len(hidden)}곳")
        if args.dry_run:
            return 0

        run_id = start_run(conn, [], list(names.values()))
        for row, detail, error in detail_rows(shown, args.workers):
            if error:
                stats["failed"] += 1
                continue
            with conn, conn.cursor() as cur:
                upsert_place(cur, row, detail)
            stats["detailed"] += 1
            stats["upserted"] += 1
        with conn, conn.cursor() as cur:
            cur.execute("delete from accessibility_places where content_id = any(%s)", (hidden,))
        status = "failed" if stats["failed"] else "completed"
        finish_run(conn, run_id, status, stats, "일부 상세 조회 실패" if stats["failed"] else None)
        log(f"완료: 저장 {stats['upserted']} · 공개 중단 {len(hidden)} · 실패 {stats['failed']}")
        return 1 if stats["failed"] else 0
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        if run_id:
            finish_run(conn, run_id, "failed", stats, type(exc).__name__)
        raise
    finally:
        conn.close()


def upsert_place(cur, row: dict[str, Any], detail: dict[str, Any]) -> None:
    address = row.get("addr") or ""
    sido, sigungu = split_address(address, str(row.get("_sync_area") or ""))
    category = str(row.get("_sync_category") or "관광지")

    def number(value: Any) -> float | None:
        try:
            return float(value) if value not in (None, "") else None
        except (TypeError, ValueError):
            return None

    cur.execute(
        """
        insert into accessibility_places (
            content_id, content_type_id, category, title, title_normalized,
            address, sido, sigungu, longitude, latitude, image_url, phone,
            accessibility, source_fetched_at, last_seen_at, updated_at
        ) values (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s,
            %s::jsonb, now(), now(), now()
        )
        on conflict (content_id) do update set
            content_type_id = excluded.content_type_id,
            category = excluded.category,
            title = excluded.title,
            title_normalized = excluded.title_normalized,
            address = excluded.address,
            sido = excluded.sido,
            sigungu = excluded.sigungu,
            longitude = excluded.longitude,
            latitude = excluded.latitude,
            image_url = excluded.image_url,
            phone = excluded.phone,
            accessibility = excluded.accessibility,
            source_fetched_at = excluded.source_fetched_at,
            last_seen_at = excluded.last_seen_at,
            updated_at = excluded.updated_at
        """,
        (
            str(row["id"]), int(row.get("type") or 0), category,
            str(row.get("title") or "이름 없음"), normalize_text(row.get("title")),
            address, sido, sigungu, number(row.get("mapx")), number(row.get("mapy")),
            row.get("image"), row.get("tel"), json.dumps(detail, ensure_ascii=False),
        ),
    )


def run_sync(args: argparse.Namespace) -> int:
    require_env()
    areas = args.areas or DEFAULT_AREAS
    categories = args.categories or DEFAULT_CATEGORIES
    unknown_areas = [area for area in areas if area not in apis.AREA]
    unknown_categories = [category for category in categories if category not in apis.CTYPE]
    if unknown_areas or unknown_categories:
        raise SystemExit(
            "알 수 없는 범위입니다. "
            + (f"지역: {', '.join(unknown_areas)}. " if unknown_areas else "")
            + (f"유형: {', '.join(unknown_categories)}." if unknown_categories else "")
        )

    # 목록 수집은 DB에 쓰지 않으므로 --dry-run에서도 실제 범위를 확인할 수 있다.
    listed = list_unique_places(areas, categories, args.page_size, args.max_items)
    log(f"목록 수집 완료: 중복 제거 후 {len(listed)}곳")
    if args.dry_run:
        log("--dry-run: Supabase 쓰기 없이 종료합니다.")
        return 0

    conn = db._connect()
    run_id: uuid.UUID | None = None
    stats: Counter[str] = Counter(listed=len(listed))
    try:
        apply_schema(conn)
        run_id = start_run(conn, areas, categories)
        log(f"동기화 시작: run_id={run_id}")

        with conn.cursor() as cur:
            for index, (row, detail, error) in enumerate(detail_rows(listed, args.workers), start=1):
                if error:
                    # 상세를 못 받았을 때 빈 값으로 덮어쓰면 기존 접근성 정보가 사라진다.
                    stats["failed"] += 1
                    continue
                stats["detailed"] += 1
                try:
                    cur.execute("savepoint place")
                    upsert_place(cur, row, detail)
                    stats["upserted"] += 1
                except Exception as exc:  # noqa: BLE001
                    # 이 장소만 되돌린다. 전체를 되돌리면 아직 확정하지 않은 앞 장소들도 사라진다.
                    cur.execute("rollback to savepoint place")
                    stats["failed"] += 1
                    log(f"저장 실패: {row.get('title') or row.get('id')} ({type(exc).__name__})")
                    continue

                # 대량 적재 중 중단돼도 앞선 결과는 남도록 작은 단위로 확정한다.
                if index % args.commit_every == 0:
                    conn.commit()
                    log(f"상세·저장 {index}/{len(listed)}곳 (상세 {stats['detailed']}, 실패 {stats['failed']})")

            conn.commit()

        finish_run(conn, run_id, "completed", stats)
        log(
            "완료: "
            f"목록 {stats['listed']} · 상세 {stats['detailed']} · 저장 {stats['upserted']} · 실패 {stats['failed']}"
        )
        return 0
    except KeyboardInterrupt:
        if run_id:
            finish_run(conn, run_id, "failed", stats, "사용자 중단")
        log("중단됨. 다음 실행 시 같은 장소는 upsert로 안전하게 갱신됩니다.")
        return 130
    except Exception as exc:  # noqa: BLE001
        if run_id:
            finish_run(conn, run_id, "failed", stats, type(exc).__name__)
        raise
    finally:
        conn.close()


def parse_csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="클리어루트 무장애 여행정보 수동 DB 갱신")
    parser.add_argument("--areas", type=parse_csv, help="쉼표로 구분한 지역. 예: 서울,부산")
    parser.add_argument("--categories", type=parse_csv, help="쉼표로 구분한 유형. 예: 관광지,문화시설")
    parser.add_argument("--page-size", type=int, default=100, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--max-items", type=int, help="지역·유형별 최대 목록 수. 시험 적재용")
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 9), metavar="1..8", help="상세 조회 동시 수")
    parser.add_argument("--commit-every", type=int, default=25, choices=range(1, 501), metavar="1..500")
    parser.add_argument("--changed-since", metavar="YYYYMMDD|auto", help="이 날짜 이후 바뀐 곳만 갱신")
    parser.add_argument("--dry-run", action="store_true", help="목록 수집만 하고 DB에는 쓰지 않음")
    return parser.parse_args()


if __name__ == "__main__":
    options = parse_args()
    raise SystemExit(run_changed(options) if options.changed_since else run_sync(options))
