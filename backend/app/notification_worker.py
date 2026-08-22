"""Railway Cron용 저장 여행 변경 감지·스마트 발송 작업.

실행 후 반드시 종료한다. API 서버 프로세스와 분리되어 실패해도 검색 서비스에는 영향을
주지 않는다.
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import user_store
from .toss_partner import TossPartnerError, messaging_enabled, send_message
from .trip_snapshot import place_signature, weather_signature

LEGACY_DIR = Path(__file__).resolve().parents[1] / "legacy"
sys.path.insert(0, str(LEGACY_DIR))

MAX_MESSAGES_PER_USER = max(1, min(9, int(os.getenv("ALERT_MAX_MESSAGES_PER_USER", "5"))))
WEATHER_TEMPLATE = os.getenv("TOSS_WEATHER_TEMPLATE_CODE", "").strip()
PLACE_TEMPLATE = os.getenv("TOSS_PLACE_TEMPLATE_CODE", "").strip()


def _payload_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _travel_date(value: Any) -> date | None:
    text = str(value or "").strip()
    for pattern in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def _weather_summary(result: dict[str, Any]) -> str:
    weather = result.get("여행일_날씨")
    if not isinstance(weather, dict):
        return "새 예보를 확인해 주세요"
    sky = str(weather.get("하늘") or "예보 업데이트")
    rain = str(weather.get("강수확률") or "")
    temperatures = ""
    if weather.get("최저기온") or weather.get("최고기온"):
        temperatures = f" {weather.get('최저기온', '')}~{weather.get('최고기온', '')}℃"
    return f"{sky}{temperatures}{f' · 비 {rain}%' if rain else ''}"[:80]


def _send(
    *,
    user_key: int,
    template: str,
    destination: str,
    request_payload: dict[str, Any],
    result: dict[str, Any],
    kind: str,
) -> bool:
    travel = _travel_date(request_payload.get("date"))
    context = {
        "destination": destination[:40],
        "travelDate": travel.strftime("%m월 %d일") if travel else "방문 예정일",
        "summary":
            _weather_summary(result)
            if kind == "weather"
            else "경사로·엘리베이터 등 접근성 정보가 업데이트됐어요",
    }
    try:
        send_message(user_key=user_key, template_code=template, context=context)
        return True
    except TossPartnerError:
        return False


def run() -> dict[str, int | bool]:
    summary: dict[str, int | bool] = {
        "messagingEnabled": messaging_enabled(),
        "checked": 0,
        "skipped": 0,
        "weatherChanged": 0,
        "placeChanged": 0,
        "sent": 0,
        "failed": 0,
    }
    subscriptions = user_store.list_alert_subscriptions(limit=1000)
    user_message_count: dict[int, int] = defaultdict(int)

    from server import _recommend

    for row in subscriptions:
        request_payload = _payload_dict(row.get("request_payload"))
        old_result = _payload_dict(row.get("result_payload"))
        region = str(request_payload.get("region") or old_result.get("지역") or "").strip()
        needs = str(request_payload.get("needs") or old_result.get("요청_니즈") or "").strip()
        origin = str(request_payload.get("origin") or "").strip()
        travel = _travel_date(request_payload.get("date"))
        if not region or not needs or (travel is not None and travel < date.today()):
            summary["skipped"] = int(summary["skipped"]) + 1
            continue

        api_date = travel.strftime("%Y%m%d") if travel else ""
        try:
            latest = _recommend(region, needs, api_date, origin)
        except Exception:
            summary["failed"] = int(summary["failed"]) + 1
            continue
        if not isinstance(latest, dict):
            summary["failed"] = int(summary["failed"]) + 1
            continue

        summary["checked"] = int(summary["checked"]) + 1
        new_weather = weather_signature(latest)
        new_place = place_signature(latest)
        old_weather = str(row.get("weather_signature") or "")
        old_place = str(row.get("place_signature") or "")
        weather_changed = bool(old_weather and new_weather and new_weather != old_weather)
        place_changed = bool(old_place and new_place and new_place != old_place)
        user_key = int(row["user_key"])
        trip_id = str(row["id"])
        destination = str(latest.get("지역") or region)
        weather_sent = False
        place_sent = False

        if weather_changed and bool(row.get("weather_alert_enabled")):
            summary["weatherChanged"] = int(summary["weatherChanged"]) + 1
            already_sent = str(row.get("last_weather_notified_signature") or "") == new_weather
            can_send = user_message_count[user_key] < MAX_MESSAGES_PER_USER
            if not already_sent and can_send and WEATHER_TEMPLATE and messaging_enabled():
                weather_sent = _send(
                    user_key=user_key,
                    template=WEATHER_TEMPLATE,
                    destination=destination,
                    request_payload=request_payload,
                    result=latest,
                    kind="weather",
                )
                if weather_sent:
                    user_message_count[user_key] += 1
                    summary["sent"] = int(summary["sent"]) + 1
                else:
                    summary["failed"] = int(summary["failed"]) + 1

        if place_changed and bool(row.get("place_alert_enabled")):
            summary["placeChanged"] = int(summary["placeChanged"]) + 1
            already_sent = str(row.get("last_place_notified_signature") or "") == new_place
            can_send = user_message_count[user_key] < MAX_MESSAGES_PER_USER
            if not already_sent and can_send and PLACE_TEMPLATE and messaging_enabled():
                place_sent = _send(
                    user_key=user_key,
                    template=PLACE_TEMPLATE,
                    destination=destination,
                    request_payload=request_payload,
                    result=latest,
                    kind="place",
                )
                if place_sent:
                    user_message_count[user_key] += 1
                    summary["sent"] = int(summary["sent"]) + 1
                else:
                    summary["failed"] = int(summary["failed"]) + 1

        # 첫 점검은 기준선만 잡는다. 변경 알림이 필요하지만 발송에 실패했다면 이전
        # 서명을 유지해 다음 예약 실행에서 다시 시도한다.
        weather_value = (
            new_weather
            if not old_weather or not weather_changed or weather_sent
            else None
        )
        place_value = (
            new_place
            if not old_place or not place_changed or place_sent
            else None
        )
        user_store.mark_alert_check(
            user_key,
            trip_id,
            result_payload=latest,
            weather_signature_value=weather_value,
            place_signature_value=place_value,
            weather_notified=weather_sent,
            place_notified=place_sent,
        )

    return summary


if __name__ == "__main__":
    try:
        print(json.dumps(run(), ensure_ascii=False))
    except user_store.UserStoreError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        raise SystemExit(1) from exc
