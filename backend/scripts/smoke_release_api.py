"""운영 ClearRoute API의 출시 전 비파괴 스모크 테스트.

실제 제보를 생성하지 않고 헬스체크, 추천, 지도 장소 찾기, CORS, 입력 검증을 점검한다.
실행: python scripts/smoke_release_api.py
"""

from __future__ import annotations

import os
import sys
from datetime import date
from typing import Any

import requests

BASE = os.getenv(
    "CLEARROUTE_API_BASE",
    "https://clearroute-api.bsfire1237.workers.dev",
).rstrip("/")
ORIGIN = "https://clearroute.web.tossmini.com"
TIMEOUT = 35
TRAVEL_DATE = date.today().strftime("%Y%m%d")


def request(method: str, path: str, **kwargs: Any) -> requests.Response:
    headers = {"Origin": ORIGIN, "Accept": "application/json"}
    headers.update(kwargs.pop("headers", {}))
    response = requests.request(
        method,
        f"{BASE}{path}",
        headers=headers,
        timeout=TIMEOUT,
        **kwargs,
    )
    return response


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    checks: list[str] = []

    health = request("GET", "/healthz")
    require(health.status_code == 200, f"healthz={health.status_code}")
    require(health.json().get("status") == "ok", "health payload")
    checks.append("헬스체크")

    headers = health.headers
    require(headers.get("X-Content-Type-Options") == "nosniff", "nosniff header")
    require(headers.get("X-Frame-Options") == "DENY", "frame header")
    checks.append("보안 헤더")

    cors = request(
        "OPTIONS",
        "/api/v1/trips/recommend",
        headers={
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Accept",
        },
    )
    require(cors.status_code in {200, 204}, f"cors={cors.status_code}")
    require(cors.headers.get("Access-Control-Allow-Origin") == ORIGIN, "cors origin")
    checks.append("토스 도메인 CORS")

    trip = request(
        "GET",
        "/api/v1/trips/recommend",
        params={"region": "부산", "needs": "휠체어", "date": TRAVEL_DATE},
    )
    require(trip.status_code == 200, f"부산 추천={trip.status_code}")
    trip_data = trip.json()
    require("data" in trip_data and "meta" in trip_data, "추천 응답 구조")
    checks.append("전국 지역 추천")

    destination = request(
        "GET",
        "/api/v1/trips/recommend",
        params={"region": "국립중앙박물관", "needs": "영유아", "date": TRAVEL_DATE},
    )
    require(destination.status_code == 200, f"목적지 추천={destination.status_code}")
    places = destination.json().get("data", {}).get("추천_관광지", [])
    require(bool(places), "목적지 결과 없음")
    require(places[0].get("이름") == "국립중앙박물관", "목적지 1위 불일치")
    checks.append("정확 목적지 추천")

    location = request(
        "GET",
        "/api/v1/report-locations/search",
        params={"query": "국립중앙박물관"},
    )
    require(location.status_code == 200, f"지도 검색={location.status_code}")
    results = location.json().get("data", [])
    require(bool(results), "지도 검색 결과 없음")
    require(all(item.get("name") and item.get("address") for item in results), "지도 응답 필드")
    checks.append("제보 지도 장소 찾기")

    short_location = request(
        "GET",
        "/api/v1/report-locations/search",
        params={"query": "가"},
    )
    require(short_location.status_code == 422, f"지도 짧은 입력={short_location.status_code}")
    checks.append("지도 입력 검증")

    invalid_report = request("POST", "/api/v1/reports")
    require(invalid_report.status_code == 422, f"빈 제보={invalid_report.status_code}")
    checks.append("제보 입력 검증")

    print("PASS: " + " · ".join(checks))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
