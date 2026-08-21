#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""클리어루트 무장애 장소 캐시의 상태를 확인한다.

실행 전 SUPABASE_PW가 필요하다. Railway 환경에서는 다음처럼 실행한다.
railway run --service clearroute-api python scripts/check_accessibility_cache.py

비밀값은 출력하지 않는다.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "legacy"))

import db  # noqa: E402


def main() -> int:
    try:
        conn = db._connect()
        with conn.cursor() as cur:
            cur.execute(
                """
                select count(*), min(source_fetched_at), max(source_fetched_at)
                from accessibility_places
                """
            )
            count, oldest, newest = cur.fetchone()
            cur.execute(
                """
                select category, count(*)
                from accessibility_places
                group by category
                order by category
                """
            )
            categories = cur.fetchall()
            cur.execute(
                """
                select title, address, accessibility
                from accessibility_places
                order by updated_at desc
                limit 10
                """
            )
            examples = cur.fetchall()
        conn.close()
    except Exception as exc:  # noqa: BLE001
        print(f"캐시 확인 실패: {type(exc).__name__}")
        return 1

    print(f"장소 수: {count}")
    print(f"가장 오래된 적재: {oldest.isoformat() if oldest else '-'}")
    print(f"가장 최근 적재: {newest.isoformat() if newest else '-'}")
    print("유형별 장소 수:")
    for category, total in categories:
        print(f"- {category}: {total}")
    print("최근 적재 예시:")
    for title, address, accessibility in examples:
        try:
            fields = len(accessibility) if isinstance(accessibility, dict) else len(__import__('json').loads(accessibility or '{}'))
        except Exception:
            fields = 0
        print(f"- {title} | {address or '-'} | 접근성 항목 {fields}개")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
