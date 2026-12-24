# -*- coding: utf-8 -*-
"""클리어루트(ClearRoute) MCP 서버 — 장벽 없는 여행 코스
무장애 여행정보 + 카카오맵 공공데이터를 활용해, 접근성이 검증된 여행 코스를 추천한다.
AbleLabs · 카카오 PlayMCP (AGENTIC PLAYER 10)"""
import os, random, re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

SVC = "클리어루트 - 장벽 없는 여행 코스"   # PlayMCP 규격: 각 도구 description에 서비스명 포함
_RO = dict(readOnlyHint=True, openWorldHint=True, destructiveHint=False)   # 모든 도구 외부 공공데이터 '조회'(읽기전용·비파괴). idempotentHint는 도구별 지정
import apis
import db
import regions
from access_rules import AVAILABLE, LIMITED, UNAVAILABLE, classify, clean_text

mcp = FastMCP("ClearRoute", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)),
              stateless_http=True, json_response=True,
              transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))  # 원격 배포 허용


import math as _math


def _normalize_sido(raw: str, full_address: str = "") -> str:
    """주소에서 읽은 시도 표기를 데이터베이스와 같은 이름으로 맞춘다."""
    return regions.normalize_sido(raw, full_address)


def _haversine_m(lat1, lon1, lat2, lon2):
    """두 좌표 간 직선거리(m). 관광지↔근처 스팟 거리 계산."""
    R = 6371000; p = _math.pi / 180
    a = 0.5 - _math.cos((lat2-lat1)*p)/2 + _math.cos(lat1*p)*_math.cos(lat2*p)*(1-_math.cos((lon2-lon1)*p))/2
    return int(2 * R * _math.asin(_math.sqrt(a)))


def _pick_transport(items, kind):
    """카카오 키워드 결과에서 렌터카·주차장 등 허브가 아닌 상호를 제외한다."""
    deny = ("렌터카", "주차장", "픽업", "정류장", "매표소", "카페")
    for it in items:
        name = it.get("name", "")
        if any(word in name for word in deny):
            continue
        if kind == "train" and (name.endswith("역") or "기차역" in name):
            return it
        if kind == "terminal" and name.endswith("터미널"):
            return it
    return None

ACCESS_LABEL = {
    "wheelchair":"휠체어", "exit":"주출입구 접근", "publictransport":"대중교통 접근",
    "parking":"장애인 주차", "restroom":"장애인 화장실", "elevator":"엘리베이터",
    "helpdog":"안내견 동반", "braileblock":"점자블록", "guidehuman":"안내 도우미",
    "audioguide":"음성안내", "bigprint":"큰 글씨", "braile":"점자자료",
    "stroller":"유아차 대여", "lactationroom":"수유실", "babysparechair":"유아용 의자",
    "brailepromotion":"점자 안내물", "guidesystem":"유도 안내 설비",
    "signguide":"수어안내", "videoguide":"영상안내",
    "route":"입구까지 가는 길", "promotion":"장애인 안내물",
    "infantsfamilyetc":"영유아 편의(기타)", "handicapetc":"장애인 편의(기타)",
    "auditorium":"장애인 관람석", "room":"장애인 객실",
    "ticketoffice":"매표소 편의", "blindhandicapetc":"시각장애 안내", "hearinghandicapetc":"청각장애 안내",
}


def _access_items(acc: dict) -> list[dict]:
    """접근성 상세 dict → 항목별 이름·원문·상태. 화면은 이 상태로 확인/주의를 나눈다."""
    items = []
    for key, value in (acc or {}).items():
        text = clean_text(value)
        if text:
            items.append({"항목": key, "이름": ACCESS_LABEL.get(key, key),
                          "내용": text, "상태": classify(value, key)})
    return items


def _summarize_access(acc: dict) -> list[str]:
    """접근성 상세 dict → 사람이 읽는 배지 리스트(원문 전체)"""
    return [f"{item['이름']}: {item['내용']}" for item in _access_items(acc)]


# 접근성 '검증'의 기준이 되는 핵심 항목(이동·편의 직접 관련)
CORE_ACCESS = {"wheelchair","exit","publictransport","parking","restroom","elevator",
               "helpdog","braileblock","guidehuman","audioguide","bigprint","braile",
               "lactationroom","babysparechair","stroller","signguide","videoguide"}

# 타겟 그룹별 검증 프로필
#  ★집중 지원(정교): 휠체어·영유아·임산부 / 그 외(시각·청각·고령)도 빠짐없이 지원
NEEDS_PROFILE = {
    # ── 집중 3그룹 ──
    "휠체어": {"keys": {"exit","publictransport","wheelchair","parking","restroom","elevator"}, "text": "휠체어", "min": 2},
    "영유아": {"keys": {"lactationroom","stroller","infantsfamilyetc","babysparechair"}, "text": None, "min": 1},
    "임산부": {"keys": {"restroom","exit","publictransport","elevator","parking"}, "text": None, "min": 2},
    # ── 그 외 무장애 니즈도 지원 ──
    "시각장애": {"keys": {"braileblock","helpdog","guidehuman","braile","audioguide","bigprint","blindhandicapetc"}, "text": None, "min": 1},
    "청각장애": {"keys": {"signguide","videoguide","hearinghandicapetc","guidehuman"}, "text": None, "min": 1},
    "고령": {"keys": {"elevator","restroom","exit","publictransport","wheelchair","parking"}, "text": None, "min": 2},
}
NEEDS_ALIAS = {
    # 휠체어 / 지체
    "휠체어이용":"휠체어","장애인":"휠체어","wheelchair":"휠체어","전동휠체어":"휠체어",
    "지체장애":"휠체어","보행장애":"휠체어","거동불편":"휠체어","다리불편":"휠체어","목발":"휠체어","보행보조":"휠체어",
    # 영유아 (아기·자녀 동반)
    "유아동반":"영유아","영유아동반":"영유아","아기":"영유아","아가":"영유아","애기":"영유아","아이":"영유아","애":"영유아",
    "유아":"영유아","baby":"영유아","베이비":"영유아","갓난아기":"영유아","신생아":"영유아","젖먹이":"영유아","돌쟁이":"영유아",
    "아들":"영유아","딸":"영유아","자녀":"영유아","애들":"영유아","꼬맹이":"영유아","어린이":"영유아",
    "유모차":"영유아","유아차":"영유아","유모차동반":"영유아","아기동반":"영유아","아이동반":"영유아","수유":"영유아",
    # 임산부
    "임신":"임산부","임신부":"임산부","임부":"임산부","임산부여행":"임산부","임신중":"임산부","만삭":"임산부","예비맘":"임산부",
    # 시각장애
    "시각":"시각장애","시각장애인":"시각장애","저시력":"시각장애","맹인":"시각장애","시각약자":"시각장애",
    # 청각장애
    "청각":"청각장애","청각장애인":"청각장애","농인":"청각장애","난청":"청각장애","청각약자":"청각장애","수어":"청각장애",
    # 고령 (어르신·부모/조부모 동반)
    "어르신":"고령","노인":"고령","고령자":"고령","시니어":"고령","실버":"고령","노부모":"고령","노모":"고령","노부":"고령",
    "부모님":"고령","부모":"고령","엄마":"고령","아빠":"고령","어머니":"고령","아버지":"고령",
    "장모님":"고령","장인어른":"고령","장인":"고령","시아버지":"고령","시어머니":"고령",
    "할머니":"고령","할아버지":"고령","조부모":"고령","외할머니":"고령","외할아버지":"고령"}

_NEEDS_STD = {"휠체어", "영유아", "임산부", "시각장애", "청각장애", "고령"}
def _norm_needs(needs: str) -> str:
    needs = (needs or "").strip()
    if not needs:
        return ""
    if needs in _NEEDS_STD:                 # 이미 표준값
        return needs
    if needs in NEEDS_ALIAS:                # 별칭 정확 일치
        return NEEDS_ALIAS[needs]
    for k, v in NEEDS_ALIAS.items():        # 조사 붙은 발화('아기랑','부모님이랑') 부분 포함 — 2글자+ 키만(오탐 방지)
        if len(k) >= 2 and k in needs:
            return v
    return needs

def _verify_score(acc: dict) -> int:
    """이용할 수 있다고 적힌 핵심 항목 수. '어려움', '없음'은 세지 않는다."""
    return sum(1 for k, v in acc.items() if k in CORE_ACCESS and classify(v, k) == AVAILABLE)


def _entrance_blocked(acc: dict, needs: str) -> bool:
    """바퀴로 이동하는 사람이 주출입구부터 들어갈 수 없다고 적힌 곳."""
    return needs == "휠체어" and classify(acc.get("exit"), "exit") == UNAVAILABLE


def _verify_for(acc: dict, needs: str):
    """needs 그룹 기준 검증 통과 여부 + 점수. needs 없으면 전체 핵심 2개+."""
    prof = NEEDS_PROFILE.get(needs)
    if not prof:
        s = _verify_score(acc)
        return s >= 2, s
    hits = [k for k in prof["keys"] if classify(acc.get(k), k) == AVAILABLE]
    if prof["text"]:   # 휠체어: 문장에 '휠체어'가 있어야 인정한다 (wheelchair 대여 항목은 예외)
        hits = [k for k in hits if k == "wheelchair" or prof["text"] in str(acc[k])]
    return len(hits) >= prof["min"] and not _entrance_blocked(acc, needs), len(hits)


NEEDS_KEYWORDS = {
    "영유아": ["수유실", "유아"],
    "휠체어": ["휠체어", "주출입구", "장애인 화장실", "엘리베이터", "장애인 주차"],
    "임산부": ["장애인 화장실", "엘리베이터", "주출입구", "대중교통"],
    "시각장애": ["점자", "안내견", "음성", "큰 글씨", "안내 도우미", "시각장애"],
    "청각장애": ["수어", "영상", "청각", "안내 도우미"],
    "고령": ["엘리베이터", "장애인 화장실", "주출입구", "휠체어", "대중교통"],
}


def _build_place(item: dict, acc: dict, needs: str) -> tuple[dict, bool]:
    """장소와 접근성 상세를 앱 카드 형식으로 바꾼다.

    '안심포인트'와 '접근성'에는 이용할 수 있다고 적힌 항목만 넣는다. 없거나 어렵다고
    적힌 항목은 '주의사항'으로 나눠, 좋은 정보처럼 보이지 않게 한다.
    """
    ok, score = _verify_for(acc, needs)
    items = _access_items(acc)
    badge = lambda it: f"{it['이름']}: {it['내용']}"  # noqa: E731
    good = [badge(it) for it in items if it["상태"] == AVAILABLE]
    caution = [badge(it) for it in items if it["상태"] in (UNAVAILABLE, LIMITED)]
    words = NEEDS_KEYWORDS.get(needs, [])
    points = [b for b in good if any(w in b for w in words)] if words else []
    place = {
        "콘텐츠ID": str(item.get("id") or ""),
        "이름": item.get("title") or "이름 없는 장소", "주소": item.get("addr"),
        "좌표": {"x": item.get("mapx"), "y": item.get("mapy")},
        "사진": item.get("image"), "전화": item.get("tel"), "거리_m": item.get("dist"),
        "안심포인트": (points or good)[:3],   # 그룹 근거를 앞세움
        "접근성": good,
        "주의사항": caution,
        "시설상태": items,
        "검증항목수": score,
        "검증": "한국관광공사 무장애 여행정보",
        "정보수집일": str(item.get("source_fetched_at") or "")[:10] or None,
    }
    if _entrance_blocked(acc, needs):
        place["목적지상태"] = "difficult"
    return place, ok


def _collect_verified(mapx, mapy, category, want, scan, needs, radius=15000):
    """좌표 반경 내에서 접근성 검증 장소를 가까운 순으로 돌려준다.

    앱 요청에서 공공 API의 목록·상세를 수십 번씩 부르지 않는다. 수동 갱신 도구가
    적재한 Supabase 캐시를 먼저 읽고, 캐시가 아직 비었을 때에만 기존 API를 보조적으로
    사용한다. 그래서 첫 사용자도 긴 대기나 504 오류 없이 결과를 받는다.
    """
    items, total = db.nearby_accessibility_places(mapx, mapy, category, radius_m=radius)
    if items:
        # DB에는 이미 상세 접근성이 같이 적재돼 있다. 추가 공공 API 호출은 없다.
        pairs = [(item, item.get("accessibility") or {}) for item in items]
    else:
        # 최초 구축 전·DB 장애 등 예외 상황만 기존 공공 API로 보조한다.
        items, total = apis.search_by_location(mapx, mapy, category, radius=radius, rows=scan)
        items = [it for it in items if it.get("id")]
        items.sort(key=lambda it: it.get("dist") or 0)
        with ThreadPoolExecutor(max_workers=8) as ex:
            accs = list(ex.map(lambda it: apis.accessibility_detail(it["id"]), items))
        pairs = list(zip(items, accs))

    verified = []
    for it, acc in pairs:
        if len(verified) >= want:
            break
        place, ok = _build_place(it, acc, needs)
        if ok:                          # 그룹 기준 미충족이면 추천하지 않는다
            verified.append(place)
    verified.sort(key=lambda p: p.get("거리_m") or 0)
    return verified, total


def _collect_in_region(sido, sigungu, center, category, want, needs):
    """시군구 안의 장소를 확인된 항목이 많은 순으로 돌려준다.

    시청 근처부터 고르면 도심에만 몰리므로, 지역 검색에서는 확인 항목 수를 먼저 본다.
    """
    items = db.region_accessibility_places(sido, sigungu, category)
    cx, cy = center
    verified = []
    for it in items:
        place, ok = _build_place(it, it.get("accessibility") or {}, needs)
        if not ok:
            continue
        try:
            place["거리_m"] = _haversine_m(float(cy), float(cx), float(it["mapy"]), float(it["mapx"]))
        except (TypeError, ValueError):
            pass
        verified.append(place)
    verified.sort(key=lambda p: (-p["검증항목수"], len(p["주의사항"]), p.get("거리_m") or 0))
    return verified[:want], len(items)


def _build_card(r: dict) -> str:
    """추천 결과 → 카카오톡에서 읽기 좋은 카드 텍스트 (호스트 무관 표시용)"""
    head = f"🦽 클리어루트 — {r['지역']} 무장애 여행 코스"
    if r.get("요청_니즈") and r["요청_니즈"] != "전체":
        head += f" · {r['요청_니즈']}"
    L = [head]
    # 날씨는 맨 위로 (여행 계획에 먼저 보이게)
    w = r.get("여행일_날씨") or {}
    if w.get("하늘"):
        L.append(f"📅 {w.get('날짜','')} 날씨 · {w['하늘']} {w.get('최저기온','')}~{w.get('최고기온','')}° · 강수 {w.get('강수확률','')}%"
                 + (f"\n⚠️ {w['주의']}" if w.get("주의") else ""))
    elif w.get("안내"):
        L.append(f"🌤️ 날씨 · {w['안내']}")

    needs = r.get("요청_니즈", "")
    hub_name = r.get("출발허브", "교통허브")

    # 🚉 교통허브/사용자 지정 출발지 — 코스 시작점
    if r.get("교통거점"):
        if r.get("출발지_지정"):
            L.append(f"\n🚉 지정 출발지 — {r.get('출발허브')}")
        else:
            base = r.get("교통거점_기준", "코스")
            L.append(f"\n🚉 교통허브 — 여기서 출발 (‘{base}’ 근처)")
        for h in r["교통거점"]:
            ph = f" ☎{h['전화']}" if h.get("전화") else ""
            L.append(f" {h['종류']} {h['이름']} ({h['거리_m']:,}m){ph}")
        L.append("   ↳ 지하철 엘리베이터·KTX 휠체어석(☎1544-7788)·저상버스 운행 여부를 확인하세요")

    def _pts(p):  # 안심포인트 → 근거 키워드만 (라벨 부분)
        return " · ".join(s.split(":")[0].strip() for s in p.get("안심포인트", []))

    def _block(p, prefix):  # 관광지 1개 → 사진·근거·주소·전화·허브에서 가는법·지도링크
        b = [f"{prefix} {p['이름']}"]
        if p.get("사진"):
            b.append(f"![{p['이름']}]({p['사진']})")
        pts = _pts(p)
        if pts:
            b.append(f"   ✅ {pts}")
        if p.get("주소"):
            b.append(f"   📍 {p['주소']}")
        if p.get("전화"):
            b.append(f"   ☎ {p['전화']}")
        if p.get("허브_km") is not None:  # 교통허브에서 가는 법 (큐레이션 동일)
            b.append(f"   🚉 {hub_name}에서 {p['허브_km']}km · 약 {p['허브_분']}분")
        c = p.get("좌표") or {}
        link = _kakao_link(p["이름"], c.get("x"), c.get("y"))
        if link:
            b.append(f"   🗺️ [카카오맵 길찾기]({link})")
        return "\n".join(b)

    # 📍 관광지 1→2→3 (장소 간 이동은 블록 사이에 끼워 동선 흐름으로)
    if r["추천_관광지"]:
        L.append("\n📍 추천 코스")
        legs = {lg["from"]: lg for lg in r.get("코스_동선", [])}
        for i, p in enumerate(r["추천_관광지"], 1):
            L.append(_block(p, f"{i}."))
            lg = legs.get(p["이름"])
            if lg:
                route_link = f" · [대중교통·택시 선택]({lg['지도']})" if lg.get("지도") else ""
                L.append(f"   ↓ 🚌🚕 {lg['거리_m']/1000:.1f}km · 차량 약 {lg['소요_분']}분{route_link}")

    # 취약계층별 차별화 — 영유아만 수유실·기저귀대 (그 외는 위 ‘안심포인트’가 그룹별 근거)
    if needs == "영유아":
        if r.get("수유실"):
            L.append("\n🤱 근처 수유실")
            for rm in r["수유실"][:3]:
                d = rm.get("거리_m")
                dist = f" {d/1000:.1f}km" if d else ""
                extra = " · ".join(filter(None, [rm.get("종류"), rm.get("아빠이용")]))
                tel = f" ☎{rm['전화']}" if rm.get("전화") else ""
                L.append(f" •{dist} {rm['이름']}" + (f" ({extra})" if extra else "") + tel)
        if r.get("기저귀대_화장실"):
            L.append("\n🍼 기저귀교환대 (공중화장실 내)")
            for t in r["기저귀대_화장실"][:3]:
                place = f" — {t['기저귀대장소']}" if t.get("기저귀대장소") else ""
                L.append(f" • {t['이름']}{place}")

    # 🚕 콜택시 — 장애인/그 외 구분 (영유아는 콜택시 대상 아님)
    if needs == "영유아":
        L.append("\n🚖 이동 팁: 유아차는 저상버스·일반 택시 이용(접이식 권장)")
    elif r.get("장애인콜택시"):
        c = r["장애인콜택시"][0]
        L.append(f"\n🚕 장애인콜택시 · {c['센터']} ☎{c['예약전화']} ({c['휠체어차량']})")

    # 음식·숙박은 맨 아래 한 줄
    if r["추천_음식점"]:
        L.append("\n🍽️ 무장애 맛집: " + " · ".join(p["이름"] for p in r["추천_음식점"]))
    if r["추천_숙박"]:
        L.append("🏨 무장애 숙소: " + " · ".join(p["이름"] for p in r["추천_숙박"]))

    L.append("\n— 공공데이터에 이용할 수 있다고 적힌 시설을 기준으로 골랐어요. 현장과 다를 수 있으니 출발 전에 전화로 확인해 주세요.")
    return "\n".join(L)

def _norm_place_name(value: str) -> str:
    return re.sub(r"[^0-9가-힣a-z]", "", (value or "").lower())


def _place_from_accessibility(item: dict, acc: dict, needs: str, *, exact: bool = False) -> tuple[dict, bool]:
    """입력한 장소 한 곳을 카드로 바꾸고, 목적지로서의 상태를 붙인다."""
    place, ok = _build_place(item, acc, needs)
    if exact:
        place["검증"] += " · 입력 장소 일치"
    if place.get("목적지상태") != "difficult":
        place["목적지상태"] = "verified" if ok else "needs_check"
    return place, ok


def _destination_note(place: dict, ok: bool) -> str:
    name = place["이름"]
    if ok:
        return f"'{name}'의 공공 접근성 정보를 확인했어요."
    if place.get("목적지상태") == "difficult":
        return f"'{name}'은 공공데이터에 휠체어로 들어가기 어렵다고 적혀 있어요. 방문 전 전화로 확인해 주세요."
    return f"'{name}'은 찾았지만, 선택한 조건에 맞는 시설 정보가 충분하지 않아요. 방문 전 전화로 확인해 주세요."


def _nearby_stays(mapx, mapy, needs: str, limit: int = 3) -> list[dict]:
    """목적지 주변 숙소를 접근성 확인 숙소 우선으로 돌려준다.

    관광공사 무장애 상세이 있는 숙소는 검증 배지를 표시한다. 부족한 개수만 카카오
    숙박 카테고리(AD5)로 채우되, 일반 숙소에는 접근성 미확인임을 명시한다.
    """
    if not mapx or not mapy:
        return []

    verified, _ = _collect_verified(
        mapx, mapy, "숙박", limit, 50, needs, radius=15000
    )
    results = list(verified[:limit])
    names = {_norm_place_name(item.get("이름", "")) for item in results}

    if len(results) < limit:
        general = apis.kakao_nearby(
            mapx, mapy, code="AD5", radius=10000, size=min(15, limit * 4)
        )
        for item in general:
            normalized = _norm_place_name(item.get("name", ""))
            if not normalized or normalized in names:
                continue
            names.add(normalized)
            results.append({
                "이름": item.get("name") or "이름 없는 숙소",
                "주소": item.get("addr"),
                "전화": item.get("phone"),
                "거리_m": item.get("dist_m"),
                "좌표": {"x": item.get("x"), "y": item.get("y")},
                "안심포인트": [],
                "접근성": [],
                "검증항목수": 0,
                "검증": "카카오 로컬 숙박 검색 · 접근성 미확인",
                "목적지상태": "not_verified",
            })
            if len(results) >= limit:
                break

    return results[:limit]


def _recommend_destination(destination: str, needs: str, date: str, origin: str) -> dict:
    """특정 장소명을 입력했을 때 그 장소의 무장애 상세를 먼저 확인한다.

    수동 적재된 DB에서 정확한 장소를 먼저 찾는다. DB에 없을 때만 카카오·관광공사
    실시간 API를 보조로 사용한다. 어느 경우에도 주변 장소를 입력 장소인 것처럼
    바꿔 보여주지 않는다.
    """
    cached = db.find_accessibility_destination(destination, limit=10)
    query_key = _norm_place_name(destination)
    matched = None
    target = None
    total = len(cached)

    if cached:
        # title_normalized 정확 일치는 DB 함수가 맨 앞으로 정렬한다.
        matched = cached[0]
        title_key = _norm_place_name(matched.get("title", ""))
        if title_key == query_key:
            target = {
                "name": matched.get("title"), "addr": matched.get("addr"),
                "x": matched.get("mapx"), "y": matched.get("mapy"),
            }

    if matched and target:
        # DB에는 목록과 상세가 함께 들어 있으므로 공공 API 추가 호출이 없다.
        acc = matched.get("accessibility") or {}
        place, condition_verified = _place_from_accessibility(matched, acc, needs, exact=True)
        place["거리_m"] = 0
        note = _destination_note(place, condition_verified)
    else:
        # DB에 없는 장소만 실시간 보조 검색을 한다.
        target_hits = apis.kakao_search(destination, 1)
        if not target_hits:
            msg = f"'{destination}' 위치를 찾지 못했어요. 장소명과 지역을 함께 적어 다시 찾아보세요."
            return {"지역": destination, "요청_니즈": needs or "전체", "안내": msg,
                    "추천_관광지": [], "추천_음식점": [], "추천_숙박": [], "표시카드": msg}
        target = target_hits[0]
        candidates, total = apis.search_by_keyword(destination, rows=10)
        candidates = [candidate for candidate in candidates if candidate.get("id")]

        def rank(candidate: dict) -> tuple[int, int]:
            title_key = _norm_place_name(candidate.get("title", ""))
            name_score = 2 if title_key == query_key else 1 if (query_key in title_key or title_key in query_key) else 0
            try:
                distance = _haversine_m(float(target["y"]), float(target["x"]), float(candidate["mapy"]), float(candidate["mapx"]))
            except (TypeError, ValueError):
                distance = 9_999_999
            return (-name_score, distance)

        candidates.sort(key=rank)
        matched = candidates[0] if candidates else None
        exact = False
        if matched:
            score, distance = rank(matched)
            exact = score < 0 and distance <= 3_000

        if matched and exact:
            acc = apis.accessibility_detail(matched["id"])
            db.cache_verified_destination(matched, acc)
            place, condition_verified = _place_from_accessibility(matched, acc, needs, exact=True)
            place["거리_m"] = 0
            note = _destination_note(place, condition_verified)
        else:
            # 관광공사 무장애 상세과 정확히 연결되지 않은 장소는 검증됐다고 표시하지 않는다.
            place = {
                "이름": target["name"], "주소": target.get("addr"),
                "좌표": {"x": target.get("x"), "y": target.get("y")},
                "안심포인트": [], "접근성": [], "검증항목수": 0,
                "검증": "카카오맵 장소 검색 · 무장애 상세 미연결",
                "목적지상태": "not_verified",
            }
            note = f"'{target['name']}'은 찾았지만, 이 장소와 정확히 연결된 공공 접근성 상세 정보는 아직 없어요. 실제 시설은 전화로 확인해 주세요."

    mapx, mapy = place["좌표"].get("x"), place["좌표"].get("y")

    # 장소 상세는 DB에서 읽혔다. 날씨와 출발지/인근역은 서로 의존하지 않으므로
    # 나란히 시작해 보조 정보가 전체 응답을 오래 붙잡지 않게 한다.
    weather = {}
    origin_hits = []
    nearby_sub = []
    nearby_stays = []
    if mapx and mapy:
        with ThreadPoolExecutor(max_workers=3) as ex:
            weather_future = ex.submit(apis.get_weather, mapy, mapx, date or None)
            stays_future = ex.submit(_nearby_stays, mapx, mapy, needs, 3)
            if origin:
                origin_future = ex.submit(apis.kakao_search, origin, 1)
                origin_hits = origin_future.result()
            else:
                subway_future = ex.submit(apis.kakao_nearby, mapx, mapy, code="SW8", radius=8000, size=1)
                nearby_sub = subway_future.result()
            weather = weather_future.result()
            nearby_stays = stays_future.result()
    elif origin:
        origin_hits = apis.kakao_search(origin, 1)

    result = {
        "지역": destination,
        "요청_니즈": needs or "전체",
        "무장애_관광지_총": total,
        "추천_관광지": [place],
        "추천_음식점": [],
        "추천_숙박": nearby_stays,
        "여행일_날씨": weather,
        "안내": note,
        "검색유형": "특정 목적지",
    }

    parts = (place.get("주소") or "").split()
    sido = _normalize_sido(parts[0] if parts else "", " ".join(parts))
    sgg = parts[1] if len(parts) > 1 else ""
    centers = db.transport_center(sgg, sido)
    if centers:
        result["장애인콜택시"] = centers

    # 출발지 또는 인근 교통거점을 해당 목적지 기준으로 안내한다.
    hubs = []
    origin_place = origin_hits[0] if origin_hits else None
    if origin_place:
        hubs.append({"종류": "📌", "이름": origin_place["name"],
                     "거리_m": _haversine_m(float(origin_place["y"]), float(origin_place["x"]), float(mapy), float(mapx)),
                     "x": origin_place["x"], "y": origin_place["y"]})
        result["출발지_지정"] = True
    elif nearby_sub:
        hubs.append({"종류": "🚇 지하철", "이름": nearby_sub[0]["name"], "거리_m": nearby_sub[0]["dist_m"], "x": nearby_sub[0].get("x"), "y": nearby_sub[0].get("y")})
    if hubs:
        hub = hubs[0]
        result["교통거점"] = hubs
        result["교통거점_기준"] = place["이름"]
        result["출발허브"] = hub["이름"]
        # 출발지를 받은 경우에만 실제 길찾기를 계산한다. 출발지 없이 인근역을
        # 안내하는 경우에는 차량 길찾기까지 기다릴 이유가 없고, 역 이름·직선거리가
        # 이동 계획의 첫 판단에 더 직접적이다.
        if origin_place and hub.get("x") and mapx and mapy:
            leg = apis.get_directions({"x": hub["x"], "y": hub["y"]}, {"x": mapx, "y": mapy})
            if leg.get("거리_m"):
                place["허브_km"] = round(leg["거리_m"] / 1000, 1)
                place["허브_분"] = leg["소요_분"]

    if needs == "영유아" and sgg:
        stations = db.diaper_stations(sgg, 5, sido)
        if stations:
            result["기저귀대_화장실"] = stations
    return result


def _recommend(region: str, needs: str = "", date: str = "", origin: str = "") -> dict:
    """광역 지역은 검증 장소 목록을, 특정 목적지는 해당 장소 상세를 돌려준다."""
    needs = _norm_needs(needs)
    area_key = regions.is_whole_sido(region) or region.strip()
    sigungu_match = None
    if area_key not in apis.AREA:
        # '강릉', '여수'는 이름이 비슷한 장소가 아니라 그 지역 전체를 뜻한다.
        matches = regions.find_sigungu(region)
        if not matches:
            return _recommend_destination(region, needs, date, origin)
        if len(matches) > 1:
            names = [f"{sido} {sgg}" for sido, sgg in matches]
            msg = f"'{region}'은 여러 곳에 있어요. 어느 지역인지 골라 주세요."
            return {"지역": region, "요청_니즈": needs or "전체", "안내": msg, "지역_후보": names,
                    "추천_관광지": [], "추천_음식점": [], "추천_숙박": [],
                    "표시카드": msg + "\n" + "\n".join(f" • {name}" for name in names)}
        sigungu_match = matches[0]
    if sigungu_match:
        mapx, mapy = apis.geocode(f"{sigungu_match[0]} {sigungu_match[1]}청")
        if not mapx:
            mapx, mapy = apis.geocode(region)
    else:
        mapx, mapy = apis.geocode(area_key)
    if not mapx:
        where = sigungu_match or (regions.normalize_sido(area_key), "")
        mapx, mapy = db.region_center(*where)
    if not mapx:
        msg = f"'{region}' 위치를 찾지 못했어요. 시·군·구나 지명으로 다시 말씀해 주세요(예: 강릉, 해운대, 서귀포)."
        return {"지역": region, "요청_니즈": needs or "전체", "안내": msg,
                "추천_관광지": [], "추천_음식점": [], "추천_숙박": [], "표시카드": msg}
    origin_place = None
    if origin:
        found = apis.kakao_search(origin, 1)
        if not found:
            msg = f"출발지 '{origin}' 위치를 찾지 못했어요. 지역을 붙여 다시 말씀해 주세요(예: 울산역, 서울역)."
            return {"지역": region, "요청_니즈": needs or "전체", "안내": msg,
                    "추천_관광지": [], "추천_음식점": [], "추천_숙박": [], "표시카드": msg}
        origin_place = found[0]
    # 목적지 정보 확인 서비스라 후보를 넓게 잡는다.
    # 지역에 데이터가 있는데도 빈 결과가 나가는 것이 가장 큰 문제였다.
    big = 90 if needs == "영유아" else 60
    with ThreadPoolExecutor(max_workers=3) as ex:
        if sigungu_match:
            center = (mapx, mapy)
            f_spots = ex.submit(_collect_in_region, *sigungu_match, center, "관광지", 6, needs)
            f_foods = ex.submit(_collect_in_region, *sigungu_match, center, "음식점", 2, needs)
        else:
            f_spots = ex.submit(_collect_verified, mapx, mapy, "관광지", 6, big, needs)
            f_foods = ex.submit(_collect_verified, mapx, mapy, "음식점", 2, 30, needs)
        f_stays = ex.submit(_nearby_stays, mapx, mapy, needs, 3)
        spots, total = f_spots.result()
        foods, _ = f_foods.result()
        stays = f_stays.result()

    away = bool(sigungu_match and not spots)  # 아래에서 찾은 곳은 다른 시군구일 수 있다.
    # 근처에서 못 찾으면 반경을 넓혀 한 번 더 찾는다. 시군구 검색은 시청 주변부터 다시 본다.
    if not spots and sigungu_match:
        spots, total_near = _collect_verified(mapx, mapy, "관광지", 6, big, needs)
        total = max(total, total_near)
    if not spots:
        spots, total_wide = _collect_verified(
            mapx, mapy, "관광지", 6, big, needs, radius=40000
        )
        total = max(total, total_wide)

    # 지정 출발지가 있으면 출발지→가장 가까운 곳→다음 가까운 곳 순으로 코스를 재배열한다.
    if origin_place and spots:
        ordered, remaining = [], spots[:]
        cx, cy = float(origin_place["x"]), float(origin_place["y"])
        while remaining:
            nxt = min(remaining, key=lambda p: _haversine_m(cy, cx, float(p["좌표"]["y"]), float(p["좌표"]["x"])))
            ordered.append(nxt); remaining.remove(nxt)
            cx, cy = float(nxt["좌표"]["x"]), float(nxt["좌표"]["y"])
        spots = ordered

    # DB에서 장소 후보를 얻은 뒤, 날씨와 교통허브는 서로 의존하지 않으므로
    # 병렬로 확인한다. 기본 검색에서는 보조 호출이 핵심 결과를 오래 막지 않는다.
    support = {"weather": {}, "sub": [], "train": [], "terminal": []}
    if spots:
        hx = float(spots[0]["좌표"]["x"]); hy = float(spots[0]["좌표"]["y"])
        with ThreadPoolExecutor(max_workers=4) as ex:
            weather_future = ex.submit(apis.get_weather, mapy, mapx, date or None)
            sub_future = ex.submit(apis.kakao_nearby, hx, hy, code="SW8", radius=8000, size=1)
            train_future = ex.submit(apis.kakao_nearby, hx, hy, query="기차역", radius=20000, size=5)
            terminal_future = ex.submit(apis.kakao_nearby, hx, hy, query="버스터미널", radius=20000, size=5)
            support["weather"] = weather_future.result()
            support["sub"] = sub_future.result()
            support["train"] = train_future.result()
            support["terminal"] = terminal_future.result()
    else:
        support["weather"] = apis.get_weather(mapy, mapx, date or None)
    weather = support["weather"]

    n = len(spots) + len(foods) + sum(1 for stay in stays if stay.get("검증항목수"))
    if n == 0:
        note = f"'{region}'에서 이용할 수 있다고 확인된 장소를 아직 찾지 못했어요."
    elif len(spots) < 2:
        note = f"'{region}'은 확인된 장소가 적어요({n}곳). 확인된 곳만 보여드려요."
    elif away:
        note = f"{sigungu_match[1]}에서는 이용할 수 있다고 적힌 관광지를 찾지 못했어요. 가까운 다른 지역을 보여드려요."
    else:
        note = f"공공데이터에 이용할 수 있다고 적힌 시설을 기준으로 골랐어요.{' (조건: '+needs+')' if needs else ''}"

    result = {
        "지역": region,
        "요청_니즈": needs or "전체",
        "무장애_관광지_총": total,
        "추천_관광지": spots,
        "추천_음식점": foods,
        "추천_숙박": stays,
        "여행일_날씨": weather,
        "안내": note,
    }
    if away and spots:
        result["다른_지역"] = True

    # 코스 지역 행정구역 (시도/시군구)
    if sigungu_match:
        sido, sgg = sigungu_match
        # 이동지원은 추천 장소가 없어도 필요한 정보다.
        if not spots:
            centers = db.transport_center(sgg, sido)
            if centers:
                result["장애인콜택시"] = centers
    else:
        parts = (spots[0].get("주소") or "").split() if spots else []
        sido = _normalize_sido(parts[0] if parts else "", " ".join(parts))
        sgg = parts[1] if len(parts) > 1 else ""

    # 교통약자 이동지원센터(장애인콜택시) + 교통거점(어떻게 오나)
    if spots:
        centers = db.transport_center(sgg, sido)
        if centers:
            result["장애인콜택시"] = centers
        # 지정 출발지는 자동 허브보다 우선. 없을 때만 첫 장소 근처 역/터미널을 찾는다.
        hx = float(spots[0]["좌표"]["x"]); hy = float(spots[0]["좌표"]["y"])
        hubs = []
        if origin_place:
            hubs.append({"종류": "📌", "이름": origin_place["name"],
                         "거리_m": _haversine_m(float(origin_place["y"]), float(origin_place["x"]), hy, hx),
                         "x": origin_place["x"], "y": origin_place["y"]})
            result["출발지_지정"] = True
        else:
            # 위에서 이미 나란히 받은 결과를 재사용한다.
            sub = support["sub"]
            if sub: hubs.append({"종류": "🚇 지하철", "이름": sub[0]["name"], "거리_m": sub[0]["dist_m"], "x": sub[0].get("x"), "y": sub[0].get("y")})
            tr = _pick_transport(support["train"], "train")
            if tr: hubs.append({"종류": "🚆 기차역", "이름": tr["name"], "거리_m": tr["dist_m"], "전화": tr.get("phone"), "x": tr.get("x"), "y": tr.get("y")})
            te = _pick_transport(support["terminal"], "terminal")
            if te: hubs.append({"종류": "🚌 터미널", "이름": te["name"], "거리_m": te["dist_m"], "x": te.get("x"), "y": te.get("y")})
        if hubs:
            hubs.sort(key=lambda h: h.get("거리_m") or 9_999_999)   # 가장 가까운 허브가 코스 출발점
            result["교통거점"] = hubs
            result["교통거점_기준"] = "사용자 지정" if origin_place else spots[0]["이름"]
            result["출발허브"] = hubs[0]["이름"]
            # 출발 허브 → 각 관광지 '가는 법'(거리·시간) — 카카오 길찾기(data.go.kr 한도 무관)
            h0 = hubs[0]
            if origin_place and h0.get("x"):
                hub_xy = {"x": h0["x"], "y": h0["y"]}
                def _hubleg(p):
                    d = apis.get_directions(hub_xy, p["좌표"])
                    if d.get("거리_m"):
                        p["허브_km"] = round(d["거리_m"] / 1000, 1)
                        p["허브_분"] = d["소요_분"]
                with ThreadPoolExecutor(max_workers=5) as ex:
                    list(ex.map(_hubleg, spots))

    # 영유아 동반: 코스 지역의 기저귀교환대 + 수유실 추가
    if needs == "영유아" and sgg:
        stations = db.diaper_stations(sgg, 5, sido)   # sido로 도시 고정('중구' 등 6개 도시 중복 방지)
        if stations:
            result["기저귀대_화장실"] = stations
            result["안내"] += f" · '{sgg}' 기저귀교환대 {len(stations)}곳 포함."
        rooms = apis.nursing_rooms(sido, sgg)
        if rooms and spots:
            cx = float(spots[0]["좌표"]["x"]); cy = float(spots[0]["좌표"]["y"])  # 코스 첫 장소 기준
            for rm in rooms:
                rm["거리_m"] = _haversine_m(cy, cx, rm["위도"], rm["경도"]) if (rm.get("위도") and rm.get("경도")) else None
            rooms.sort(key=lambda r: r["거리_m"] if r["거리_m"] is not None else 9_999_999)
            result["수유실"] = rooms[:5]

    # 코스 동선 (관광지 간 이동: 거리·시간·택시요금) — 카카오 길찾기 (data.go.kr 한도와 무관)
    if origin_place and len(spots) >= 2:
        pairs = list(zip(spots, spots[1:]))
        def _leg(pair):
            a, b = pair
            ac, bc = a["좌표"], b["좌표"]
            route = (f"https://map.kakao.com/link/from/{quote(a['이름'])},{ac['y']},{ac['x']}"
                     f"/to/{quote(b['이름'])},{bc['y']},{bc['x']}")
            return {"from": a["이름"], "to": b["이름"], "지도": route,
                    **apis.get_directions(ac, bc)}
        with ThreadPoolExecutor(max_workers=5) as ex:
            result["코스_동선"] = [lg for lg in ex.map(_leg, pairs) if lg.get("거리_m")]

    result["표시카드"] = _build_card(result)
    return result


def _kakao_link(name, mapx, mapy):
    """좌표 → 카카오맵 길찾기 딥링크 (위도=mapy, 경도=mapx)"""
    from urllib.parse import quote
    return f"https://map.kakao.com/link/to/{quote(name)},{mapy},{mapx}" if mapx and mapy else ""

def _nearest_hub(mapx, mapy):
    """장소 좌표 → 가장 가까운 교통허브(지하철 우선, 없으면 기차역)"""
    if not (mapx and mapy):
        return ""
    sub = apis.kakao_nearby(mapx, mapy, code="SW8", radius=3000, size=1)
    if sub:
        return f"🚉 {sub[0]['name']} ({sub[0]['dist_m']:,}m)"
    tr = _pick_transport(apis.kakao_nearby(mapx, mapy, query="기차역", radius=12000, size=5), "train")
    if tr:
        return f"🚆 {tr['name']} ({tr['dist_m']:,}m)"
    return ""

def _find_places(region: str, needs: str = "", category: str = "관광지", count: int = 6) -> str:
    """무장애 장소 상세 목록(마크다운). barrierfree_trip mode='목록'에서 호출."""
    needs = _norm_needs(needs)
    mapx, mapy = apis.geocode(region)
    if not mapx:
        return f"'{region}' 위치를 찾지 못했어요. 시·군·구나 지명으로 다시(예: 강릉, 해운대)."
    places, total = _collect_verified(mapx, mapy, category, count, count * 4, needs)
    if not places:
        return f"'{region}'에서 '{needs or '무장애'}' 조건으로 검증된 {category}를 찾지 못했어요. 다른 조건/지역을 시도해 주세요."
    head = f"### ♿ {region} 무장애 {category} — 검증 {len(places)}곳" + (f" · {needs}" if needs else "")
    L = [head]
    for i, p in enumerate(places, 1):
        L.append(f"\n**{i}. {p['이름']}**")
        if p.get("사진"):
            L.append(f"![{p['이름']}]({p['사진']})")
        pts = " · ".join(s.split(":")[0].strip() for s in p.get("안심포인트", []))
        if pts:
            L.append(f"✅ {pts}")
        if p.get("주소"):
            L.append(f"📍 {p['주소']}")
        if p.get("전화"):
            L.append(f"☎ {p['전화']}")
        hub = _nearest_hub((p.get("좌표") or {}).get("x"), (p.get("좌표") or {}).get("y"))
        if hub:
            L.append(hub)
        link = _kakao_link(p["이름"], (p.get("좌표") or {}).get("x"), (p.get("좌표") or {}).get("y"))
        if link:
            L.append(f"🗺️ [카카오맵 길찾기]({link})")
    L.append(f'\n— 공공데이터에 이용할 수 있다고 적힌 곳이에요. 출발 전에 전화로 확인해 주세요.\n↔ 동선 코스로 묶으려면 "{region} 코스"라고 해주세요.')
    return "\n".join(L)


def _norm_mode(mode: str) -> str:
    """mode/발화 → '코스' 또는 '목록' (애매하면 코스)."""
    m = (mode or "").strip()
    if any(k in m for k in ["목록", "리스트", "여행지", "장소", "갈만", "가볼", "명소", "스팟", "list"]):
        return "목록"
    return "코스"


@mcp.tool(annotations=ToolAnnotations(title="클리어루트 무장애 여행(코스·목록)", idempotentHint=False, **_RO))
def barrierfree_trip(region: str, needs: str = "", mode: str = "코스", category: str = "관광지", date: str = "", origin: str = "") -> str:
    """[클리어루트 - 장벽 없는 여행 코스] 무장애 여행을 '코스' 또는 '목록'으로 안내합니다.
    ▶ mode="코스"(기본): 관광지+맛집+숙박을 교통허브 출발·가까운 동선으로 묶은 큐레이션(+장애인콜택시·날씨). '여행/코스/일정 추천, 짜줘'.
    ▶ mode="목록": 검증된 무장애 장소를 사진·근거·전화·교통허브까지 상세 목록으로. '갈만한 곳/여행지/좋은 곳/장소'.
      애매하면 코스. 매번 다른 결과. 반환 마크다운을 요약하지 말고 그대로 보여주세요.
    region: 강원/강릉/해운대 등(시도·시군구·지명). needs: 휠체어/영유아/임산부/시각장애/청각장애/고령.
    category(목록 전용): 관광지/음식점/숙박. date: 여행일 YYYYMMDD(선택, 날씨 반영).
    origin(코스 전용): 사용자가 지정한 출발지(예: 울산역, 서울역). 지정 시 자동 교통허브보다 반드시 우선합니다."""
    if _norm_mode(mode) == "목록":
        return _find_places(region, needs, category)
    card = _recommend(region, needs, date, origin).get("표시카드", "")
    if not card:
        return f"'{region}' 코스를 만들지 못했어요. 시·군·구나 지명으로 다시 시도해 주세요."
    if "위치를 찾지 못했" in card:   # 지역 인식 실패 안내엔 상호안내(코스↔목록) 생략
        return card
    return card + f'\n\n↔ 장소만 쭉 보고 싶으면 "{region} 목록"이라고 해주세요.'


@mcp.tool(annotations=ToolAnnotations(title="클리어루트 장소 접근성 상세", idempotentHint=True, **_RO))
def get_place_accessibility(content_id: str) -> dict:
    """[클리어루트 - 장벽 없는 여행 코스] 특정 장소(content_id)의 무장애 접근성 상세를 조회합니다."""
    acc = apis.accessibility_detail(content_id)
    if not acc:
        return {"content_id": content_id, "접근성": [],
                "안내": "해당 장소의 무장애 상세정보를 찾지 못했어요. 코스·목록 결과의 장소 ID인지 확인해 주세요."}
    return {"content_id": content_id, "접근성": _summarize_access(acc), "원본": acc}


@mcp.tool(annotations=ToolAnnotations(title="클리어루트 교통약자 길안내", idempotentHint=True, **_RO))
def how_to_get_there(destination: str, origin: str = "") -> str:
    """[클리어루트 - 장벽 없는 여행 코스] 목적지까지 교통약자 맞춤 가는 법을 안내합니다 — 가까운 지하철역·기차역·버스터미널,
    지역 장애인콜택시(전화번호), 택시 경로(출발지 입력 시), KTX 휠체어석 등.
    (반환 마크다운을 요약하지 말고 그대로 보여주세요)"""
    d = apis.kakao_search(destination, 1)
    if not d:
        return f"'{destination}' 위치를 찾지 못했습니다. 지역을 붙여 다시 시도해 주세요(예: '울산 송정공원')."
    dest = d[0]
    link = _kakao_link(dest["name"], dest["x"], dest["y"])
    parts = (dest["addr"] or "").split()
    sido = _normalize_sido(parts[0] if parts else "", " ".join(parts))
    sgg = parts[1] if len(parts) > 1 else ""
    L = [f"🧭 **{dest['name']}** 가는 법 (교통약자)", f"📍 {dest['addr']}", f"🗺️ [카카오맵 길찾기]({link})", ""]

    taxi = db.transport_center(sgg, sido)
    if taxi:
        t = taxi[0]
        L.append(f"🚖 **장애인콜택시** · {t['센터']} ☎{t['예약전화']} ({t['휠체어차량']})")

    subways = apis.kakao_nearby(dest["x"], dest["y"], code="SW8", radius=5000, size=2)
    if subways:
        L.append("🚇 **가까운 지하철역** · " + ", ".join(f"{s['name']}({s['dist_m']:,}m)" for s in subways))
    tr = _pick_transport(apis.kakao_nearby(dest["x"], dest["y"], query="기차역", radius=15000, size=5), "train")
    if tr:
        L.append(f"🚆 **가까운 기차역** · {tr['name']}({tr['dist_m']:,}m)" + (f" ☎{tr['phone']}" if tr.get("phone") else ""))
    tm = _pick_transport(apis.kakao_nearby(dest["x"], dest["y"], query="버스터미널", radius=15000, size=5), "terminal")
    if tm:
        L.append(f"🚌 **가까운 버스터미널** · {tm['name']}({tm['dist_m']:,}m)")

    if origin:
        o = apis.kakao_search(origin, 1)
        if o:
            route = apis.get_directions(o[0], dest)
            if route.get("거리_m"):
                oc = o[0]
                route_link = (f"https://map.kakao.com/link/from/{quote(oc['name'])},{oc['y']},{oc['x']}"
                              f"/to/{quote(dest['name'])},{dest['y']},{dest['x']}")
                L.append(f"🚌🚕 **{oc['name']}에서 이동**: {route['거리_m']/1000:.1f}km · 차량 약 {route['소요_분']}분"
                         f" · [대중교통·택시 선택]({route_link})")
        else:
            L.append(f"⚠️ 출발지 '{origin}'을 찾지 못해 목적지 주변 교통정보만 안내합니다.")

    L.append("\n♿ **교통약자 팁**: 지하철 엘리베이터·KTX 휠체어석(코레일 ☎1544-7788)·저상버스 운행 여부를 출발 전에 확인하세요.")
    return "\n".join(L)


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        sys.stdout.reconfigure(encoding="utf-8")
        import json
        print(json.dumps(_recommend("강원"), ensure_ascii=False, indent=2))
    else:
        # --http(원격 배포) / 기본 stdio(로컬). 배포 환경(PORT 존재)이면 자동 http.
        transport = "streamable-http" if ("--http" in sys.argv or os.environ.get("PORT")) else "stdio"
        mcp.run(transport=transport)



