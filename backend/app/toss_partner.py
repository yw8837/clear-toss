"""앱인토스 파트너 서버 API 클라이언트.

mTLS 인증서와 토큰은 서버에서만 사용한다. 개인정보는 요청하지 않고 앱별 userKey만
로그인 세션에 사용한다.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx


BASE_URL = "https://apps-in-toss-api.toss.im"
_TIMEOUT = httpx.Timeout(15.0, connect=10.0)


class TossPartnerError(RuntimeError):
    """앱인토스 파트너 API 실패."""


def _truthy(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def login_enabled() -> bool:
    return _truthy("TOSS_LOGIN_ENABLED") and _certificate_pair() is not None


def messaging_enabled() -> bool:
    return _truthy("TOSS_MESSAGING_ENABLED") and _certificate_pair() is not None


def _write_secret_file(name: str, value: str) -> str:
    path = Path("/tmp") / name
    if not path.exists() or path.read_text(encoding="utf-8") != value:
        path.write_text(value, encoding="utf-8")
        path.chmod(0o600)
    return str(path)


def _certificate_pair() -> tuple[str, str] | None:
    cert_path = os.getenv("TOSS_MTLS_CERT_PATH", "").strip()
    key_path = os.getenv("TOSS_MTLS_KEY_PATH", "").strip()
    if cert_path and key_path and Path(cert_path).is_file() and Path(key_path).is_file():
        return cert_path, key_path

    cert_pem = os.getenv("TOSS_MTLS_CERT_PEM", "").strip().replace("\\n", "\n")
    key_pem = os.getenv("TOSS_MTLS_KEY_PEM", "").strip().replace("\\n", "\n")
    if "BEGIN CERTIFICATE" in cert_pem and "BEGIN" in key_pem and "PRIVATE KEY" in key_pem:
        return (
            _write_secret_file("clearroute-toss-cert.pem", cert_pem + "\n"),
            _write_secret_file("clearroute-toss-key.pem", key_pem + "\n"),
        )
    return None


def _client() -> httpx.Client:
    cert = _certificate_pair()
    if cert is None:
        raise TossPartnerError("mTLS certificate is not configured")
    return httpx.Client(base_url=BASE_URL, cert=cert, timeout=_TIMEOUT)


def _success_payload(response: httpx.Response) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError as exc:
        raise TossPartnerError("invalid partner API response") from exc
    if response.status_code >= 400:
        raise TossPartnerError(f"partner API HTTP {response.status_code}")
    if not isinstance(payload, dict) or payload.get("resultType") != "SUCCESS":
        error = payload.get("error") if isinstance(payload, dict) else None
        code = error.get("errorCode") if isinstance(error, dict) else "UNKNOWN"
        raise TossPartnerError(f"partner API failed: {code}")
    success = payload.get("success")
    if not isinstance(success, dict):
        raise TossPartnerError("partner API success payload missing")
    return success


def exchange_login(authorization_code: str, referrer: str) -> int:
    """인가 코드를 userKey로 바꾼다. 토스 토큰은 이 함수 밖으로 내보내지 않는다."""
    if not login_enabled():
        raise TossPartnerError("toss login is not enabled")
    if referrer not in {"DEFAULT", "SANDBOX"}:
        raise TossPartnerError("invalid login referrer")

    with _client() as client:
        token_response = client.post(
            "/api-partner/v1/apps-in-toss/user/oauth2/generate-token",
            json={"authorizationCode": authorization_code, "referrer": referrer},
        )
        token_payload = _success_payload(token_response)
        access_token = token_payload.get("accessToken")
        if not isinstance(access_token, str) or not access_token:
            raise TossPartnerError("access token missing")

        me_response = client.get(
            "/api-partner/v1/apps-in-toss/user/oauth2/login-me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        me_payload = _success_payload(me_response)
        user_key = me_payload.get("userKey")
        try:
            parsed = int(user_key)
        except (TypeError, ValueError) as exc:
            raise TossPartnerError("user key missing") from exc
        if parsed <= 0:
            raise TossPartnerError("invalid user key")
        return parsed


def send_message(*, user_key: int, template_code: str, context: dict[str, Any]) -> dict[str, Any]:
    if not messaging_enabled():
        raise TossPartnerError("toss messaging is not enabled")
    if not template_code:
        raise TossPartnerError("message template is not configured")
    with _client() as client:
        response = client.post(
            "/api-partner/v1/apps-in-toss/messenger/send-message",
            headers={"x-toss-user-key": str(user_key)},
            json={"templateSetCode": template_code, "context": context},
        )
    return _success_payload(response)
