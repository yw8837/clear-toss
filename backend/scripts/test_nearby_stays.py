"""주변 숙소 결합 정책을 외부 API 없이 검증한다."""
from __future__ import annotations

import sys
from pathlib import Path

LEGACY_DIR = Path(__file__).resolve().parents[1] / "legacy"
sys.path.insert(0, str(LEGACY_DIR))

import server


def main() -> None:
    verified = {
        "이름": "서울역 안심호텔",
        "주소": "서울 중구",
        "거리_m": 400,
        "검증항목수": 3,
        "안심포인트": ["엘리베이터"],
        "검증": "한국관광공사 무장애 여행정보",
    }
    server._collect_verified = lambda *args, **kwargs: ([verified], 1)
    server.apis.kakao_nearby = lambda *args, **kwargs: [
        {"name": "서울역 안심호텔", "addr": "서울 중구", "dist_m": 400, "x": "1", "y": "2"},
        {"name": "일반호텔 A", "addr": "서울 용산구", "dist_m": 800, "x": "3", "y": "4"},
        {"name": "일반호텔 B", "addr": "서울 중구", "dist_m": 1100, "x": "5", "y": "6"},
    ]

    stays = server._nearby_stays("126.9", "37.5", "휠체어", 3)
    assert [item["이름"] for item in stays] == ["서울역 안심호텔", "일반호텔 A", "일반호텔 B"]
    assert stays[0]["검증항목수"] == 3
    assert stays[1]["검증항목수"] == 0
    assert stays[1]["목적지상태"] == "not_verified"
    assert "접근성 미확인" in stays[1]["검증"]
    print("통과: 접근성 숙소 우선·일반 숙소 보완·중복 제거가 정상입니다.")


if __name__ == "__main__":
    main()
