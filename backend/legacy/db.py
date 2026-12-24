# -*- coding: utf-8 -*-
"""클리어루트 Supabase(PostgreSQL) 조회 모듈.

이 모듈은 두 종류의 데이터를 읽는다.

1. 이미 운영 중인 장애인콜택시·기저귀교환대 데이터.
2. `scripts/sync_accessibility.py`가 수동 적재한 한국관광공사 무장애 여행정보 캐시.

앱은 두 번째 캐시를 먼저 사용한다. DB에 정보가 없는 경우에만 기존 공공 API를
보조적으로 호출하므로, 첫 사용자도 긴 대기나 504 오류를 겪지 않는다.
"""

from __future__ import annotations

import json
import math
import os
from typing import Any

import psycopg2

import regions

# 접속 정보는 모두 환경변수로 주입한다. 소스에는 어떤 비밀값도 두지 않는다.
CONN = dict(
    host=os.environ.get("SUPABASE_HOST", "aws-1-ap-northeast-2.pooler.supabase.com").strip(),
    port=int(os.environ.get("SUPABASE_PORT", "5432").strip() or 5432),
    user=os.environ.get("SUPABASE_USER", "postgres.xeygfowktwmfnydghorl").strip(),
    password=os.environ.get("SUPABASE_PW", "").strip(),
    dbname=os.environ.get("SUPABASE_DB", "postgres").strip(),
)


def _connect():
    """비밀번호가 환경변수로 설정된 경우에만 연결한다."""
    if not CONN["password"]:
        raise RuntimeError("SUPABASE_PW is not configured")
    return psycopg2.connect(**CONN, connect_timeout=10)


# 시도 표기 혼용(충북/충청북도 등) 대비 주소 접두어 쌍. 나머지는 앞 2글자로 유일.
_SIDO_PREF = {
    "충청북도": ("충청북", "충북"), "충청남도": ("충청남", "충남"),
    "전북특별자치도": ("전라북", "전북"), "전라남도": ("전라남", "전남"),
    "경상북도": ("경상북", "경북"), "경상남도": ("경상남", "경남"),
}


def diaper_stations(sigungu: str, limit: int = 5, sido: str = ""):
    """해당 시군구의 기저귀교환대 보유 화장실 목록 (영유아 동반용)."""
    if not sigungu:
        return []
    try:
        c = _connect()
        cur = c.cursor()
        if sido:
            p1, p2 = _SIDO_PREF.get(sido, (sido[:2], sido[:2]))
            cur.execute(
                "select name, addr, diaper_place from toilets "
                "where sigungu=%s and (addr like %s or addr like %s) limit %s",
                (sigungu, p1 + "%", p2 + "%", limit),
            )
        else:
            cur.execute(
                "select name, addr, diaper_place from toilets where sigungu=%s limit %s",
                (sigungu, limit),
            )
        rows = cur.fetchall()
        c.close()
        return [{"이름": n, "주소": a, "기저귀대장소": d} for n, a, d in rows]
    except Exception:
        return []


def _serves(row, sigungu: str, sido: str) -> bool:
    """이동지원센터 행이 이 시군구를 운행하는지 이름과 운행지역 글로 판단한다."""
    name, area = str(row[0] or ""), str(row[4] or "")
    if "광역" in name or any(word in area for word in ("전역", "전지역", "전 지역", "도내")):
        return True
    stem = sigungu[:-1] if len(sigungu) >= 3 else sigungu
    return bool(stem) and (stem in area or stem in name)


def transport_center(sigungu: str, sido: str = ""):
    """방문 지역의 교통약자 이동지원센터(장애인콜택시)를 찾는다.

    같은 시도 안에서만 찾는다. 시군구 전용 센터가 있으면 그것을 먼저 쓰고,
    없으면 그 시도의 광역센터를 쓴다. 시도를 모르면 아무것도 돌려주지 않는다.
    엉뚱한 지역 번호를 보여주느니 안 보여주는 편이 낫기 때문이다.
    """
    sigungu = (sigungu or "").strip()
    sido = (sido or "").strip()
    if not sido:
        return []

    base = (
        "select name, phone, wheelchair_cars, hours, area "
        "from transport_centers where sido = %s"
    )
    order = " order by wheelchair_cars desc nulls last"

    try:
        c = _connect()
        cur = c.cursor()

        rows = []
        if sigungu:
            cur.execute(base + " and sigungu = %s" + order, (sido, sigungu))
            rows = cur.fetchall()
        if not rows:
            cur.execute(base + " and (sigungu is null or sigungu = '')" + order, (sido,))
            rows = cur.fetchall()[:3]
        if not rows:
            # 다른 시군구에 등록된 센터는 이 지역까지 운행한다고 적힌 경우에만 보여준다.
            cur.execute(base + order, (sido,))
            rows = [row for row in cur.fetchall() if _serves(row, sigungu, sido)][:3]

        c.close()
        return [
            {"센터": n, "예약전화": p, "휠체어차량": f"{w}대", "운영": h, "운행지역": a}
            for n, p, w, h, a in rows
        ]
    except Exception:
        return []


# ---------------------------------------------------------------------------
# 무장애 여행정보 캐시 읽기
# ---------------------------------------------------------------------------
def _normalize_text(value: str | None) -> str:
    """장소명 비교용으로 공백·기호·대소문자 차이를 없앤다."""
    return "".join(char for char in (value or "").lower().strip() if char.isalnum())


def _json_dict(value: Any) -> dict[str, Any]:
    """psycopg2 설정에 따라 dict 또는 JSON 문자열로 오는 값을 통일한다."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _row_to_place(row: tuple[Any, ...], distance_m: int | None = None) -> dict[str, Any]:
    """DB 행을 기존 추천 엔진이 기대하는 공통 장소 형식으로 바꾼다."""
    (
        content_id, content_type_id, category, title, address, longitude, latitude,
        image_url, phone, accessibility, source_fetched_at,
    ) = row
    return {
        "id": str(content_id),
        "type": int(content_type_id or 0),
        "category": category,
        "title": title,
        "addr": address or "",
        "mapx": str(longitude) if longitude is not None else "",
        "mapy": str(latitude) if latitude is not None else "",
        "image": image_url,
        "tel": phone,
        "accessibility": _json_dict(accessibility),
        "source_fetched_at": source_fetched_at.isoformat() if source_fetched_at else None,
        "dist": distance_m,
    }


def nearby_accessibility_places(
    longitude: str | float,
    latitude: str | float,
    category: str,
    radius_m: int = 15000,
    candidate_limit: int = 240,
) -> tuple[list[dict[str, Any]], int]:
    """좌표 주변의 적재된 장소를 가까운 순으로 가져온다.

    PostGIS 확장을 전제로 하지 않는다. Supabase 기본 PostgreSQL에서도 작동하도록
    Haversine 식으로 거리를 계산한다. 먼저 경계 상자로 줄인 뒤 정확한 거리식을
    적용하므로 전국 데이터여도 빠르다.

    테이블이 아직 없거나 DB가 잠시 연결되지 않으면 빈 결과를 돌린다. 호출자는 그때
    기존 공공 API 폴백을 사용한다.
    """
    try:
        lon = float(longitude)
        lat = float(latitude)
    except (TypeError, ValueError):
        return [], 0

    # 위도 1도는 약 111.32km. 경도는 위도에 따라 달라진다.
    lat_delta = radius_m / 111_320
    lon_delta = radius_m / max(111_320 * math.cos(math.radians(lat)), 1)

    sql = """
        with candidates as (
            select
                content_id, content_type_id, category, title, address,
                longitude, latitude, image_url, phone, accessibility, source_fetched_at,
                (6371000 * 2 * asin(sqrt(
                    power(sin(radians((latitude - %s) / 2)), 2) +
                    cos(radians(%s)) * cos(radians(latitude)) *
                    power(sin(radians((longitude - %s) / 2)), 2)
                )))::integer as distance_m
            from accessibility_places
            where category = %s
              and latitude is not null and longitude is not null
              and latitude between %s and %s
              and longitude between %s and %s
        )
        select content_id, content_type_id, category, title, address,
               longitude, latitude, image_url, phone, accessibility, source_fetched_at,
               distance_m
        from candidates
        where distance_m <= %s
        order by distance_m asc, title asc
        limit %s
    """
    try:
        conn = _connect()
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    lat, lat, lon, category,
                    lat - lat_delta, lat + lat_delta,
                    lon - lon_delta, lon + lon_delta,
                    radius_m, candidate_limit,
                ),
            )
            rows = cur.fetchall()
        conn.close()
        places = [_row_to_place(row[:-1], distance_m=row[-1]) for row in rows]
        return places, len(places)
    except Exception:
        return [], 0


def region_accessibility_places(sido: str, sigungu: str, category: str, limit: int = 400) -> list[dict[str, Any]]:
    """시군구 안에 적재된 장소를 모두 가져온다.

    적재된 sido 열은 옛 규칙으로 잘못 바뀐 행이 있을 수 있어(전남이 광주로 저장됨),
    원문 주소의 첫 낱말로 시도를 확인한다.
    """
    try:
        conn = _connect()
        with conn.cursor() as cur:
            cur.execute(
                """
                select content_id, content_type_id, category, title, address,
                       longitude, latitude, image_url, phone, accessibility, source_fetched_at
                from accessibility_places
                where category = %s
                  and split_part(address, ' ', 1) = any(%s)
                  and (sigungu = %s or split_part(address, ' ', 2) = %s)
                order by content_id
                limit %s
                """,
                (category, regions.address_prefixes(sido), sigungu, sigungu, limit),
            )
            rows = cur.fetchall()
        conn.close()
        return [_row_to_place(row) for row in rows]
    except Exception:
        return []


def region_center(sido: str, sigungu: str = "") -> tuple[str | None, str | None]:
    """적재된 장소들의 가운데 좌표. 지도 검색이 멈춰도 지역 찾기가 되게 한다.

    원본에 나라 밖 좌표가 섞여 있어 한국 범위만 쓰고, 평균 대신 가운데 값을 쓴다.
    """
    try:
        conn = _connect()
        with conn.cursor() as cur:
            cur.execute(
                """
                select percentile_cont(0.5) within group (order by longitude),
                       percentile_cont(0.5) within group (order by latitude)
                from accessibility_places
                where split_part(address, ' ', 1) = any(%s)
                  and (%s = '' or split_part(address, ' ', 2) = %s)
                  and longitude between 124 and 132 and latitude between 33 and 39
                """,
                (regions.address_prefixes(sido), sigungu, sigungu),
            )
            x, y = cur.fetchone()
        conn.close()
        return (str(x), str(y)) if x and y else (None, None)
    except Exception:
        return None, None


def find_accessibility_destination(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """입력한 목적지와 이름이 같은, 혹은 매우 유사한 DB 장소를 찾는다.

    정확히 일치한 장소를 첫 번째에 두고, 그 뒤에 부분 일치 후보를 붙인다. 이를 통해
    '국립중앙박물관' 입력 시 주변 장소가 아니라 그 장소 자체를 먼저 보여준다.
    """
    normalized = _normalize_text(query)
    if not normalized:
        return []

    sql = """
        select content_id, content_type_id, category, title, address,
               longitude, latitude, image_url, phone, accessibility, source_fetched_at
        from accessibility_places
        where title_normalized = %s
           or title_normalized like %s
        order by
            case when title_normalized = %s then 0 else 1 end,
            length(title_normalized) asc,
            title asc
        limit %s
    """
    try:
        conn = _connect()
        with conn.cursor() as cur:
            cur.execute(sql, (normalized, f"%{normalized}%", normalized, limit))
            rows = cur.fetchall()
        conn.close()
        return [_row_to_place(row) for row in rows]
    except Exception:
        return []


def accessibility_cache_stats() -> dict[str, Any]:
    """운영 점검용 캐시 통계. API 응답에는 노출하지 않는다."""
    try:
        conn = _connect()
        with conn.cursor() as cur:
            cur.execute(
                """
                select count(*), min(source_fetched_at), max(source_fetched_at)
                from accessibility_places
                """
            )
            count, oldest, newest = cur.fetchone()
        conn.close()
        return {
            "count": int(count or 0),
            "oldest": oldest.isoformat() if oldest else None,
            "newest": newest.isoformat() if newest else None,
        }
    except Exception:
        return {"count": 0, "oldest": None, "newest": None}


# searchKeyword2로 정확히 확인된 목적지는 다음 검색부터 DB에서 바로 찾을 수 있도록
# 같은 테이블에 보강한다. 이것은 자동 크롤링이 아니라 사용자가 실제로 찾은 장소를
# 안전하게 한 곳씩 보완하는 캐시다.
_CONTENT_CATEGORY = {
    12: "관광지", 14: "문화시설", 15: "행사", 25: "여행코스",
    28: "레포츠", 32: "숙박", 38: "쇼핑", 39: "음식점",
}


def cache_verified_destination(item: dict[str, Any], accessibility: dict[str, Any]) -> bool:
    """정확한 장소 검색에서 확인된 공공 접근성 상세를 DB에 보강한다.

    실패해도 현재 응답을 실패로 만들지 않는다. 이 함수는 사용자 요청의 결과를
    더 느리게 하기 위한 것이 아니라, 다음 사용자 요청을 더 빠르게 만들기 위한
    보조 저장이다.
    """
    content_id = str(item.get("id") or "").strip()
    title = str(item.get("title") or "").strip()
    if not content_id or not title or not accessibility:
        return False

    address = str(item.get("addr") or "")
    parts = address.split()
    first = parts[0] if parts else ""
    # 입력 항목의 주소는 대개 표준 시도명이지만, 별칭일 때에도 적재 자체는 허용한다.
    sido = first
    sigungu = parts[1] if len(parts) > 1 else ""

    try:
        content_type = int(item.get("type") or 0)
    except (TypeError, ValueError):
        content_type = 0
    category = _CONTENT_CATEGORY.get(content_type, "관광지")

    def number(value: Any) -> float | None:
        try:
            return float(value) if value not in (None, "") else None
        except (TypeError, ValueError):
            return None

    try:
        conn = _connect()
        with conn.cursor() as cur:
            cur.execute(
                """
                insert into accessibility_places (
                    content_id, content_type_id, category, title, title_normalized,
                    address, sido, sigungu, longitude, latitude, image_url, phone,
                    accessibility, source_fetched_at, last_seen_at, updated_at
                ) values (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s,
                    %s::jsonb, now(), now(), now()
                )
                on conflict (content_id) do update set
                    content_type_id = excluded.content_type_id,
                    category = excluded.category,
                    title = excluded.title,
                    title_normalized = excluded.title_normalized,
                    address = excluded.address,
                    sido = excluded.sido,
                    sigungu = excluded.sigungu,
                    longitude = excluded.longitude,
                    latitude = excluded.latitude,
                    image_url = excluded.image_url,
                    phone = excluded.phone,
                    accessibility = excluded.accessibility,
                    source_fetched_at = excluded.source_fetched_at,
                    last_seen_at = excluded.last_seen_at,
                    updated_at = excluded.updated_at
                """,
                (
                    content_id, content_type, category, title, _normalize_text(title),
                    address, sido, sigungu, number(item.get("mapx")), number(item.get("mapy")),
                    item.get("image"), item.get("tel"), json.dumps(accessibility, ensure_ascii=False),
                ),
            )
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False
