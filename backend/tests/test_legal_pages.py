"""공개 약관 페이지가 로그인 등록에 사용할 수 있는지 검증한다."""

from __future__ import annotations

import os
import sys
from pathlib import Path


os.environ["WARMUP_ENABLED"] = "false"
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app.main import app


def main_test() -> None:
    client = TestClient(app)

    for path, title in (
        ("/terms", "클리어루트 서비스 이용약관"),
        ("/privacy", "클리어루트 개인정보 처리방침"),
    ):
        response = client.get(path)
        assert response.status_code == 200, f"{path}가 공개되지 않았습니다."
        assert response.headers["content-type"].startswith("text/html")
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["content-security-policy"] == (
            "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'none'"
        )
        assert '<html lang="ko">' in response.text
        assert f"<h1>{title}</h1>" in response.text

    print("통과: 공개 이용약관과 개인정보 처리방침이 보안 헤더와 함께 제공됩니다.")


if __name__ == "__main__":
    main_test()
