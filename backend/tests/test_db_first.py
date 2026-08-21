"""DB 우선 추천 로직의 핵심 안전성 테스트.

외부 공공 API가 느리거나 실패해도 DB에 데이터가 있으면 추천 결과가 즉시 나와야 한다.
이 테스트는 DB 적중 시 API 목록·상세 호출이 발생하지 않는지를 확인한다.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

# server.py가 import하는 MCP 모듈은 이 테스트 대상이 아니다. 가벼운 가짜를 넣어
# 추천 함수만 불러온다.
mcp_pkg = types.ModuleType("mcp")
mcp_server = types.ModuleType("mcp.server")
mcp_fast = types.ModuleType("mcp.server.fastmcp")
mcp_security = types.ModuleType("mcp.server.transport_security")
mcp_types = types.ModuleType("mcp.types")


class FastMCP:
    def __init__(self, *_args, **_kwargs):
        pass

    def tool(self, **_kwargs):
        def decorator(fn):
            return fn
        return decorator


class TransportSecuritySettings:
    def __init__(self, **_kwargs):
        pass


class ToolAnnotations:
    def __init__(self, **_kwargs):
        pass


mcp_fast.FastMCP = FastMCP
mcp_security.TransportSecuritySettings = TransportSecuritySettings
mcp_types.ToolAnnotations = ToolAnnotations
# psycopg2가 없는 테스트 환경에서는 DB 연결 자체가 목적이 아니므로,
# 조회 함수 자리만 가진 가짜 DB 모듈을 넣는다.
db_fake = types.ModuleType("db")
db_fake.nearby_accessibility_places = lambda *_args, **_kwargs: ([], 0)
db_fake.find_accessibility_destination = lambda *_args, **_kwargs: []
db_fake.transport_center = lambda *_args, **_kwargs: []
db_fake.diaper_stations = lambda *_args, **_kwargs: []

sys.modules.update({
    "mcp": mcp_pkg,
    "mcp.server": mcp_server,
    "mcp.server.fastmcp": mcp_fast,
    "mcp.server.transport_security": mcp_security,
    "mcp.types": mcp_types,
    "db": db_fake,
})

# import 시 실제 모듈을 찾게 하되, 아래에서 함수별로 가짜를 대입한다.
work = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(work / "legacy"))

spec = importlib.util.spec_from_file_location("clearroute_server_test", work / "legacy" / "server.py")
server = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(server)

calls = {"db_nearby": 0, "api_list": 0, "api_detail": 0, "db_dest": 0}


def fail_api_list(*_args, **_kwargs):
    calls["api_list"] += 1
    raise AssertionError("DB 적중 시 공공 API 목록을 호출하면 안 됩니다")


def fail_api_detail(*_args, **_kwargs):
    calls["api_detail"] += 1
    raise AssertionError("DB 적중 시 공공 API 상세를 호출하면 안 됩니다")


cached_place = {
    "id": "100", "type": 12, "category": "관광지", "title": "국립중앙박물관",
    "addr": "서울특별시 용산구 서빙고로 137", "mapx": "126.9800", "mapy": "37.5238",
    "image": "", "tel": "02-2077-9000", "dist": 1200,
    "accessibility": {
        "wheelchair": "휠체어 대여 가능", "exit": "휠체어 출입 가능", "elevator": "엘리베이터 있음",
        "restroom": "장애인 화장실 있음", "parking": "장애인 주차 가능",
    },
}


def db_nearby(*_args, **_kwargs):
    calls["db_nearby"] += 1
    return [cached_place], 1


def db_destination(query, limit=10):
    calls["db_dest"] += 1
    return [cached_place] if query == "국립중앙박물관" else []

# 지역 추천은 DB만 사용해야 한다.
server.db.nearby_accessibility_places = db_nearby
server.apis.search_by_location = fail_api_list
server.apis.accessibility_detail = fail_api_detail

places, total = server._collect_verified("126.98", "37.56", "관광지", 1, 60, "휠체어")
assert calls["db_nearby"] == 1, calls
assert calls["api_list"] == 0, calls
assert calls["api_detail"] == 0, calls
assert total == 1
assert places[0]["이름"] == "국립중앙박물관"
assert places[0]["검증"] == "한국관광공사 무장애 여행정보"

# 특정 목적지도 DB 정확 일치를 먼저 써야 한다. 외부 날씨·교통 호출은 빈 값으로 짧게 막는다.
server.db.find_accessibility_destination = db_destination
server.db.transport_center = lambda *_args: []
server.apis.kakao_search = lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("DB 적중 시 카카오 장소 검색 금지"))
server.apis.get_weather = lambda *_args, **_kwargs: {}
server.apis.kakao_nearby = lambda *_args, **_kwargs: []
server.apis.get_directions = lambda *_args, **_kwargs: {}

result = server._recommend_destination("국립중앙박물관", "휠체어", "", "")
assert calls["db_dest"] == 1, calls
assert result["추천_관광지"][0]["이름"] == "국립중앙박물관"
assert result["추천_관광지"][0]["목적지상태"] == "verified"
assert "입력 장소 일치" in result["추천_관광지"][0]["검증"]

print("OK: DB 적중 시 지역·목적지 모두 공공 API 목록/상세를 호출하지 않고 결과를 반환합니다.")


