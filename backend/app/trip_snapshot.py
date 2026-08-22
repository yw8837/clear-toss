"""저장 여행의 의미 있는 날씨·장소 변경만 감지하는 안정 서명."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def _digest(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def weather_signature(result: dict[str, Any]) -> str:
    weather = result.get("여행일_날씨")
    if not isinstance(weather, dict) or not weather:
        return ""
    stable = {
        "하늘": str(weather.get("하늘") or ""),
        "최저기온": str(weather.get("최저기온") or ""),
        "최고기온": str(weather.get("최고기온") or ""),
        "강수확률": str(weather.get("강수확률") or ""),
        "주의": str(weather.get("주의") or ""),
        "안내": str(weather.get("안내") or ""),
    }
    return _digest(stable)


def place_signature(result: dict[str, Any]) -> str:
    places = result.get("추천_관광지")
    if not isinstance(places, list):
        return ""
    stable_places: list[dict[str, Any]] = []
    for place in places[:6]:
        if not isinstance(place, dict):
            continue
        stable_places.append(
            {
                "이름": str(place.get("이름") or ""),
                "주소": str(place.get("주소") or ""),
                "목적지상태": str(place.get("목적지상태") or ""),
                "안심포인트": sorted(str(item) for item in (place.get("안심포인트") or [])),
                "접근성": sorted(str(item) for item in (place.get("접근성") or [])),
            }
        )
    stable_places.sort(key=lambda item: (item["이름"], item["주소"]))
    return _digest(stable_places) if stable_places else ""
