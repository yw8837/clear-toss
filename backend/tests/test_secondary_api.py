"""날씨 캐시와 보조 지도 API 실패 처리를 검증한다."""

from __future__ import annotations

import importlib.util
from pathlib import Path

work = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("clearroute_apis_test", work / "legacy" / "apis.py")
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)

calls = 0


class FakeResponse:
    def json(self):
        return {
            "response": {
                "body": {
                    "items": {
                        "item": [
                            {"fcstDate": "20260821", "category": "SKY", "fcstValue": "1"},
                            {"fcstDate": "20260821", "category": "PTY", "fcstValue": "0"},
                            {"fcstDate": "20260821", "category": "POP", "fcstValue": "10"},
                            {"fcstDate": "20260821", "category": "TMN", "fcstValue": "18"},
                            {"fcstDate": "20260821", "category": "TMX", "fcstValue": "26"},
                        ]
                    }
                }
            }
        }


def fake_get(*_args, **_kwargs):
    global calls
    calls += 1
    return FakeResponse()


module.requests.get = fake_get
first = module.get_weather(37.56, 126.98, "20260821")
second = module.get_weather(37.56, 126.98, "20260821")
assert calls == 1, f"날씨 캐시 미적용: 호출 {calls}회"
assert first == second
assert first["하늘"] == "맑음"
assert first["강수확률"] == 10

# 지도 보조 정보가 실패해도 예외가 앱으로 퍼지면 안 된다.
def raises(*_args, **_kwargs):
    raise TimeoutError("test timeout")

module.requests.get = raises
assert module.kakao_search("서울역", 1) == []
assert module.kakao_nearby("126.97", "37.55", code="SW8") == []
assert module.get_directions({"x": "126.97", "y": "37.55"}, {"x": "126.98", "y": "37.56"}).get("안내")

print("OK: 날씨는 동일 격자·날짜에서 한 번만 호출되고, 지도 보조 API 실패는 안전하게 비어 처리됩니다.")

