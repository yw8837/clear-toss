"""토스 계정 연결·저장 API의 인증과 입력 경계를 외부 서비스 없이 검증한다."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["WARMUP_ENABLED"] = "false"
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app import main


SESSION_TOKEN = "test-session-token-with-safe-length"
SAVED_ID = "11111111-1111-4111-8111-111111111111"


def main_test() -> None:
    captured: dict = {}
    os.environ["TOSS_UNLINK_CALLBACK_AUTH"] = "Basic test-callback-secret"
    main.login_enabled = lambda: True
    main.messaging_enabled = lambda: False
    main.exchange_login = lambda code, referrer: 12345
    main.user_store.create_session = lambda user_key: {
        "token": SESSION_TOKEN,
        "expiresAt": "2099-12-31T00:00:00+00:00",
    }
    main.user_store.session_user = lambda token: 12345 if token == SESSION_TOKEN else None

    def fake_save(user_key, request_payload, result_payload, **kwargs):
        captured.update(kwargs)
        return {
            "id": SAVED_ID,
            "createdAt": "2026-08-23T00:00:00+00:00",
            "updatedAt": "2026-08-23T00:00:00+00:00",
            "request": request_payload,
            "result": result_payload,
            "alerts": {"weather": False, "place": False, "agreed": False},
        }

    main.user_store.save_trip = fake_save
    client = TestClient(main.app)

    status = client.get("/api/v1/auth/status")
    assert status.status_code == 200
    assert status.json()["data"] == {"loginEnabled": True, "messagingEnabled": False}

    exchange = client.post(
        "/api/v1/auth/toss/exchange",
        json={"authorizationCode": "authorization-code", "referrer": "SANDBOX"},
    )
    assert exchange.status_code == 200
    assert exchange.json()["data"]["sessionToken"] == SESSION_TOKEN

    unauthorized = client.get("/api/v1/saved-trips")
    assert unauthorized.status_code == 401

    payload = {
        "id": "legacy-local-id-20260823",
        "request": {"region": "서울로7017", "needs": "휠체어", "date": "2026-08-30"},
        "result": {"지역": "서울로7017", "추천_관광지": [{"이름": "서울로7017"}]},
    }
    saved = client.post(
        "/api/v1/saved-trips",
        headers={"Authorization": f"Bearer {SESSION_TOKEN}"},
        json=payload,
    )
    assert saved.status_code == 200
    assert captured["trip_id"] is None, "이전 버전 비UUID 저장 번호는 서버 UUID로 이관해야 한다."

    oversized = {
        "request": {"region": "서울로7017", "needs": "휠체어"},
        "result": {
            "지역": "서울로7017",
            "추천_관광지": [{"이름": "서울로7017"}],
            "과대데이터": "가" * (main.MAX_SAVED_RESULT_BYTES + 1),
        },
    }
    rejected = client.post(
        "/api/v1/saved-trips",
        headers={"Authorization": f"Bearer {SESSION_TOKEN}"},
        json=oversized,
    )
    assert rejected.status_code == 413

    invalid_id = client.delete(
        "/api/v1/saved-trips/not-a-uuid",
        headers={"Authorization": f"Bearer {SESSION_TOKEN}"},
    )
    assert invalid_id.status_code == 422

    unlinked: list[int] = []
    main.user_store.unlink_user = lambda user_key: unlinked.append(user_key)
    unauthorized_unlink = client.post(
        "/api/v1/auth/toss/unlink",
        json={"userKey": 12345, "referrer": "UNLINK"},
    )
    assert unauthorized_unlink.status_code == 401
    unlink = client.post(
        "/api/v1/auth/toss/unlink",
        headers={"Authorization": "Basic test-callback-secret"},
        json={"userKey": 12345, "referrer": "WITHDRAWAL_TERMS"},
    )
    assert unlink.status_code == 200
    assert unlinked == [12345]

    console_callback_test = client.post(
        "/api/v1/auth/toss/unlink",
        headers={
            "Authorization": "Basic test-callback-secret",
            "Origin": "https://apps-in-toss.toss.im",
        },
        json={"userKey": 0, "referrer": "UNLINK"},
    )
    assert console_callback_test.status_code == 200
    assert unlinked == [12345]

    print("통과: 로그인·저장 경계와 인증된 연결 해제 콜백이 정상입니다.")


if __name__ == "__main__":
    main_test()
