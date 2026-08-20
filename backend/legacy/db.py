# -*- coding: utf-8 -*-
"""Supabase(PostGIS) 조회 — 공중화장실 기저귀교환대 (영유아 타겟)"""
import os, psycopg2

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
_SIDO_PREF = {"충청북도": ("충청북", "충북"), "충청남도": ("충청남", "충남"),
              "전북특별자치도": ("전라북", "전북"), "전라남도": ("전라남", "전남"),
              "경상북도": ("경상북", "경북"), "경상남도": ("경상남", "경남")}

def diaper_stations(sigungu: str, limit: int = 5, sido: str = ""):
    """해당 시군구의 기저귀교환대 보유 화장실 목록 (영유아 동반용).
    ※ '중구' 등은 6개 도시에 존재 → sido의 주소 접두어로 도시를 고정(원본 sido 컬럼은 오염돼 addr 기준)."""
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
                (sigungu, p1 + "%", p2 + "%", limit))
        else:
            cur.execute(
                "select name, addr, diaper_place from toilets where sigungu=%s limit %s",
                (sigungu, limit))
        rows = cur.fetchall()
        c.close()
        return [{"이름": n, "주소": a, "기저귀대장소": d} for n, a, d in rows]
    except Exception:
        return []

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
            # 시군구 전용 센터를 먼저 찾는다.
            cur.execute(base + " and sigungu = %s" + order, (sido, sigungu))
            rows = cur.fetchall()

        if not rows:
            # 시군구 센터가 없으면 같은 시도의 광역센터를 쓴다.
            cur.execute(
                base + " and (sigungu is null or sigungu = '')" + order,
                (sido,),
            )
            rows = cur.fetchall()[:3]

        if not rows:
            # 그래도 없으면 같은 시도 안에서 아무 센터나 찾는다.
            cur.execute(base + order, (sido,))
            rows = cur.fetchall()[:3]

        c.close()
        return [{"센터": n, "예약전화": p, "휠체어차량": f"{w}대", "운영": h, "운행지역": a}
                for n, p, w, h, a in rows]
    except Exception:
        return []
