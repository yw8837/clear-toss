#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""실제 Supabase 적재 데이터로 DB 우선 조회를 점검한다.

이 스크립트는 배포 전에 Railway 환경변수로 실행한다.
공공 API 상세 호출이 다시 병목이 되지 않도록, 도시 검색과 특정 목적지 검색의
응답 시간·첫 결과·출처·목적지 상태를 확인한다.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "legacy"))

import db  # noqa: E402
import server  # noqa: E402


def check_region(name: str) -> bool:
    started = time.monotonic()
    result = server._recommend(name, "휠체어", "", "")
    elapsed = time.monotonic() - started
    places = result.get("추천_관광지") or []
    first = places[0] if places else {}
    ok = bool(places) and first.get("검증") == "한국관광공사 무장애 여행정보"
    print(
        f"{'OK' if ok else 'NG'} 지역 {name} | {elapsed:.1f}s | "
        f"장소 {len(places)} | 1위={first.get('이름', '-')} | 출처={first.get('검증', '-')}"
    )
    return ok


def check_destination(name: str) -> bool:
    started = time.monotonic()
    result = server._recommend_destination(name, "휠체어", "", "")
    elapsed = time.monotonic() - started
    places = result.get("추천_관광지") or []
    first = places[0] if places else {}
    ok = first.get("이름") == name and first.get("목적지상태") == "verified"
    print(
        f"{'OK' if ok else 'NG'} 목적지 {name} | {elapsed:.1f}s | "
        f"1위={first.get('이름', '-')} | 상태={first.get('목적지상태', '-')}"
    )
    return ok


def main() -> int:
    stats = db.accessibility_cache_stats()
    print(f"DB 캐시: {stats.get('count', 0)}곳 | 최신 적재={stats.get('newest') or '-'}")
    checks = [
        check_region("서울"),
        check_region("부산"),
        check_region("제주"),
        check_destination("국립중앙박물관"),
        check_destination("경복궁"),
    ]
    failures = len(checks) - sum(checks)
    print(f"검사 결과: {len(checks) - failures}/{len(checks)} 통과")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
