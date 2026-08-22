"""notification_worker의 변경 감지·중복 방지 로직을 외부 API 없이 검증한다."""
from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app import notification_worker as worker
from app.trip_snapshot import place_signature, weather_signature


OLD_RESULT = {
    "지역": "서울로7017",
    "여행일_날씨": {"하늘": "맑음", "최저기온": "18", "최고기온": "26", "강수확률": "10"},
    "추천_관광지": [{"이름": "서울로7017", "주소": "서울 중구", "안심포인트": ["엘리베이터"]}],
}
NEW_RESULT = {
    "지역": "서울로7017",
    "여행일_날씨": {"하늘": "비", "최저기온": "17", "최고기온": "22", "강수확률": "80"},
    "추천_관광지": [{"이름": "서울로7017", "주소": "서울 중구", "안심포인트": ["엘리베이터", "장애인 화장실"]}],
}


def subscription(*, baseline: bool) -> dict:
    return {
        "id": "11111111-1111-4111-8111-111111111111",
        "user_key": 12345,
        "request_payload": {"region": "서울로7017", "needs": "휠체어", "date": "20991231", "origin": ""},
        "result_payload": OLD_RESULT,
        "weather_signature": weather_signature(OLD_RESULT) if baseline else "",
        "place_signature": place_signature(OLD_RESULT) if baseline else "",
        "weather_alert_enabled": True,
        "place_alert_enabled": True,
        "notification_agreed": True,
        "last_weather_notified_signature": "",
        "last_place_notified_signature": "",
    }


def run_case(*, baseline: bool, send_ok: bool):
    marks: list[dict] = []
    sent: list[str] = []
    fake_server = ModuleType("server")
    fake_server._recommend = lambda *args, **kwargs: NEW_RESULT  # type: ignore[attr-defined]
    sys.modules["server"] = fake_server

    worker.user_store.list_alert_subscriptions = lambda limit=1000: [subscription(baseline=baseline)]
    worker.user_store.mark_alert_check = lambda user_key, trip_id, **kwargs: marks.append(kwargs)
    worker.messaging_enabled = lambda: True
    worker.WEATHER_TEMPLATE = "WEATHER"
    worker.PLACE_TEMPLATE = "PLACE"

    def fake_send(**kwargs):
        sent.append(kwargs["kind"])
        return send_ok

    worker._send = fake_send
    summary = worker.run()
    assert len(marks) == 1
    return summary, marks[0], sent


def main() -> None:
    baseline_summary, baseline_mark, baseline_sent = run_case(baseline=False, send_ok=True)
    assert baseline_summary["sent"] == 0
    assert baseline_sent == []
    assert baseline_mark["weather_signature_value"] == weather_signature(NEW_RESULT)
    assert baseline_mark["place_signature_value"] == place_signature(NEW_RESULT)

    changed_summary, changed_mark, changed_sent = run_case(baseline=True, send_ok=True)
    assert changed_summary["sent"] == 2
    assert changed_sent == ["weather", "place"]
    assert changed_mark["weather_notified"] is True
    assert changed_mark["place_notified"] is True

    failed_summary, failed_mark, failed_sent = run_case(baseline=True, send_ok=False)
    assert failed_summary["failed"] == 2
    assert failed_sent == ["weather", "place"]
    assert failed_mark["weather_signature_value"] is None
    assert failed_mark["place_signature_value"] is None

    print("통과: 알림 기준선·변경 발송·실패 재시도 로직이 정상입니다.")


if __name__ == "__main__":
    main()
