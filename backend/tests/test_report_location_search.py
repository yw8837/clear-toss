"""제보 위치 찾기 API의 입력 검증과 응답 정규화 테스트."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
import sys

os.environ.setdefault("DATA_KEY", "test-data-key")
os.environ.setdefault("KAKAO_KEY", "test-kakao-key")
os.environ.setdefault("SOOYU_KEY", "test-sooyu-key")
os.environ.setdefault("SUPABASE_PW", "test-supabase-password")

work = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(work))

from app import main  # noqa: E402


class RequestStub:
    class Client:
        host = "location-search-test"

    client = Client()


async def run() -> None:
    import apis

    original = apis.kakao_search
    try:
        apis.kakao_search = lambda query, size: [
            {
                "name": "국립중앙박물관",
                "addr": "서울특별시 용산구 서빙고로 137",
                "x": "126.9800",
                "y": "37.5238",
            },
            {"name": "주소 없는 장소", "addr": "", "x": "0", "y": "0"},
        ]
        response = await main.search_report_locations(RequestStub(), "국립중앙박물관")
        assert response == {
            "data": [
                {
                    "name": "국립중앙박물관",
                    "address": "서울특별시 용산구 서빙고로 137",
                    "x": "126.9800",
                    "y": "37.5238",
                }
            ]
        }, response
    finally:
        apis.kakao_search = original


asyncio.run(run())
print("OK: 지도 장소 검색 결과에서 제보에 필요한 이름·주소·좌표만 반환합니다.")
