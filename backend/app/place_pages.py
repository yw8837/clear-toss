"""검색으로 찾아올 수 있는 장소·지역 페이지.

앱 화면은 자바스크립트로 그려서 검색엔진이 읽기 어렵다. 이 페이지는 서버가 완성된 글로 보내고,
자바스크립트와 외부 파일을 전혀 쓰지 않아 화면 낭독기와 느린 연결에서도 그대로 읽힌다.
정보가 없는 항목은 없다고 쓰지 않고 '아직 몰라요'로 쓴다.
/en 페이지는 방한 외국인용이다. 측정값과 판정은 영어로 보여주고, 공공데이터의 한국어 원문은
기계 번역으로 뜻이 바뀌지 않도록 원문 그대로 둔다.
"""
from __future__ import annotations

import os
import re
import threading
import time
from collections import Counter
from html import escape
from typing import Any
from urllib.parse import quote, urlencode

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from psycopg2.extras import RealDictCursor

from .field_store import approved_checks, merge_checks
from .measurements import STANDARD
from .report_store import _db_conn

router = APIRouter(include_in_schema=False)

WEB_BASE_URL = os.getenv("WEB_BASE_URL", "https://clearroute-web.bsfire1237.workers.dev").rstrip("/")
CONTENT_SECURITY_POLICY = (
    "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
INDEX_TTL_SECONDS = 3600
SITEMAP_LIMIT = 50_000  # 사이트맵 파일 하나에 담을 수 있는 주소 수
WHOLE = "전체"  # 시군구가 없는 세종에 쓴다.
CATEGORY_ORDER = ("숙박", "관광지", "문화시설", "음식점", "레포츠", "쇼핑")
STATE_LABEL = {"available": "✓ 이용할 수 있다고 적혀 있어요", "limited": "△ 일부만 되거나 불편이 있어요",
               "unavailable": "✕ 이용하기 어렵다고 적혀 있어요", "unknown": "? 뜻이 분명하지 않아요"}
WHO = {"surveyor": "조사원", "visitor": "방문자", "facility": "시설"}

STATE_LABEL_EN = {"available": "✓ Listed as available", "limited": "△ Partly available or with difficulty",
                  "unavailable": "✕ Listed as difficult or not available", "unknown": "? Not clear from the listing"}
WHO_EN = {"surveyor": "a trained surveyor", "visitor": "a visitor", "facility": "the venue"}
ACCESS_EN = {
    "wheelchair": "Wheelchair rental", "exit": "Main entrance", "publictransport": "Getting there by public transport",
    "parking": "Accessible parking", "restroom": "Accessible restroom", "elevator": "Elevator",
    "helpdog": "Assistance dogs", "braileblock": "Tactile paving", "guidehuman": "Staff assistance",
    "audioguide": "Audio guide", "bigprint": "Large print", "braile": "Braille materials", "stroller": "Stroller rental",
    "lactationroom": "Nursing room", "babysparechair": "High chair", "signguide": "Sign language guide",
    "videoguide": "Video guide", "route": "Public transport route", "promotion": "Accessible leaflets",
    "infantsfamilyetc": "Facilities for young children", "handicapetc": "Other accessibility notes",
    "auditorium": "Wheelchair seating", "room": "Accessible room", "ticketoffice": "Ticket office",
    "blindhandicapetc": "Notes for blind visitors", "hearinghandicapetc": "Notes for deaf visitors",
}
CATEGORY_EN = {"숙박": "Places to stay", "관광지": "Attractions", "문화시설": "Culture", "음식점": "Restaurants",
               "레포츠": "Outdoor activities", "쇼핑": "Shopping", "행사": "Events", "여행코스": "Travel courses"}
SIDO_EN = {
    "서울특별시": "Seoul", "부산광역시": "Busan", "대구광역시": "Daegu", "인천광역시": "Incheon", "광주광역시": "Gwangju",
    "대전광역시": "Daejeon", "울산광역시": "Ulsan", "세종특별자치시": "Sejong", "경기도": "Gyeonggi",
    "강원특별자치도": "Gangwon", "충청북도": "Chungbuk", "충청남도": "Chungnam", "전북특별자치도": "Jeonbuk",
    "전라남도": "Jeonnam", "경상북도": "Gyeongbuk", "경상남도": "Gyeongnam", "제주특별자치도": "Jeju",
}
SIDO_BY_SLUG = {name.lower(): sido for sido, name in SIDO_EN.items()}

_index_lock = threading.Lock()
_index: tuple[float, list[dict[str, Any]]] | None = None


def region_of(address: str | None) -> tuple[str, str] | None:
    """주소에서 (시도, 시군구)를 얻는다. 알 수 없으면 지역 페이지에 넣지 않는다."""
    import regions

    parts = (address or "").split()
    if not parts:
        return None
    sido = regions.normalize_sido(parts[0], address or "")
    names = regions.SIGUNGU.get(sido)
    if names is None:
        return None
    if not names:
        return sido, WHOLE
    return (sido, parts[1]) if len(parts) > 1 and parts[1] in names else None


def region_path(region: tuple[str, str]) -> str:
    return f"/region/{quote(region[0])}/{quote(region[1])}"


def _rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    conn = _db_conn()
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def place_index() -> list[dict[str, Any]]:
    """접근성 내용이 한 줄이라도 있는 장소. 내용이 빈 페이지를 검색엔진에 알리지 않는다."""
    global _index
    with _index_lock:
        if _index and time.monotonic() - _index[0] < INDEX_TTL_SECONDS:
            return _index[1]
        rows = _rows(
            "select content_id, title, category, address, source_fetched_at::date as fetched "
            "from accessibility_places where accessibility <> '{}'::jsonb order by title, content_id"
        )
        for row in rows:
            row["region"] = region_of(row["address"])
        _index = (time.monotonic(), rows)
        return rows


FOOTER_KO = (
    "<p>공공데이터 출처: 한국관광공사 무장애 여행정보. 현장은 달라질 수 있으니 가기 전에 전화로 확인해 주세요.</p>"
    '<nav aria-label="바로가기"><a href="/region">지역별로 보기</a><a href="/terms">이용약관</a>'
    '<a href="/privacy">개인정보 처리방침</a></nav>'
)
FOOTER_EN = (
    "<p>Public data source: Korea Tourism Organization, barrier-free travel information. "
    "Conditions change, so please check with the venue before you go.</p>"
    '<nav aria-label="More"><a href="/en/region">Browse by region</a></nav>'
)


def _page(title: str, description: str, path: str, body: str, *, index: bool = True, status: int = 200,
          lang: str = "ko", other: str = "") -> HTMLResponse:
    robots = "" if index else '<meta name="robots" content="noindex" />'
    english = lang == "en"
    alternate = ""
    if other:  # 같은 내용의 다른 언어 주소. 검색엔진이 여행자 언어에 맞는 쪽을 보여준다.
        ko_path, en_path = (other, path) if english else (path, other)
        alternate = "".join(f'<link rel="alternate" hreflang="{code}" href="{escape(WEB_BASE_URL + target)}" />'
                            for code, target in (("ko", ko_path), ("en", en_path)))
    switch = f'<a href="{escape(other)}" lang="{"ko" if english else "en"}">{"한국어" if english else "English"}</a>' if other else ""
    brand = "StepFree Trip" if english else "스텝프리 트립"
    footer = FOOTER_EN if english else FOOTER_KO
    html = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{escape(title)} | {brand}</title>
<meta name="description" content="{escape(description)}" />
<link rel="canonical" href="{escape(WEB_BASE_URL + path)}" />
<meta property="og:title" content="{escape(title)}" />
<meta property="og:description" content="{escape(description)}" />
<meta property="og:locale" content="{"en_US" if english else "ko_KR"}" />
{alternate}
{robots}
<style>
:root {{ color-scheme: light; color: #191f28; background: #fff; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", sans-serif; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-size: 17px; line-height: 1.6; word-break: keep-all; overflow-wrap: anywhere; }}
main, header, footer {{ width: min(100% - 32px, 680px); margin: 0 auto; }}
header {{ display: flex; justify-content: space-between; padding: 16px 0; }}
h1 {{ margin: 8px 0; font-size: 28px; line-height: 1.35; }}
h2 {{ margin: 36px 0 12px; font-size: 21px; }}
p {{ margin: 0 0 12px; }}
a {{ color: #1b64da; }}
header a, nav a, .list a {{ display: inline-flex; align-items: center; min-height: 44px; }}
nav a {{ margin-right: 16px; }}
.sub {{ color: #4e5968; font-size: 16px; }}
.go {{ display: flex; align-items: center; justify-content: center; min-height: 56px; margin: 20px 0; padding: 12px 16px; border-radius: 14px; background: #1b64da; color: #fff; font-weight: 700; text-align: center; text-decoration: none; }}
a:focus-visible {{ outline: 3px solid #191f28; outline-offset: 3px; }}
dl {{ margin: 0; }}
dl > div {{ padding: 14px 0; border-top: 1px solid #d1d6db; }}
dt {{ font-weight: 700; }}
dd {{ margin: 4px 0 0; }}
.list {{ margin: 0; padding: 0; list-style: none; }}
.list li {{ border-top: 1px solid #d1d6db; padding: 6px 0; }}
footer {{ margin-top: 48px; padding: 20px 0 48px; border-top: 1px solid #d1d6db; color: #4e5968; font-size: 16px; }}
</style>
</head>
<body>
<header><a href="{"/en/region" if english else "/"}">{brand}</a>{switch}</header>
<main>
{body}
</main>
<footer>
{footer}
</footer>
</body>
</html>"""
    return HTMLResponse(html, status_code=status, headers={
        "Cache-Control": "public, max-age=3600" if status == 200 else "no-store",
        "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    })


def _not_found(path: str, lang: str = "ko") -> HTMLResponse:
    if lang == "en":
        return _page("Page not found", "This page does not exist.", path,
                     '<h1>Page not found</h1><a class="go" href="/en/region">Browse by region</a>',
                     index=False, status=404, lang="en")
    return _page("페이지를 찾지 못했어요", "주소가 바뀌었거나 없는 페이지예요.", path,
                 '<h1>페이지를 찾지 못했어요</h1><p>주소가 바뀌었거나 없는 페이지예요.</p>'
                 '<a class="go" href="/">가실 곳 찾아보기</a>', index=False, status=404)


def _unavailable(path: str, lang: str = "ko") -> HTMLResponse:
    # 장애 중의 빈 화면을 검색엔진이 '없는 페이지'로 기억하지 않도록 503으로 답한다.
    if lang == "en":
        page = _page("Please try again soon", "We could not load this page.", path,
                     "<h1>We could not load this page</h1><p>Please try again in a few minutes.</p>",
                     index=False, status=503, lang="en")
    else:
        page = _page("잠시 후 다시 열어 주세요", "지금은 정보를 불러오지 못했어요.", path,
                     "<h1>지금은 정보를 불러오지 못했어요</h1><p>잠시 후 다시 열어 주세요.</p>", index=False, status=503)
    page.headers["Retry-After"] = "300"
    return page


def _number(value: float) -> str:
    return f"{value:g}"


def _measured(place: dict[str, Any]) -> tuple[str, set[str]]:
    found = place.get("실측") or {}
    lines = []
    for item in STANDARD["items"]:
        entry = found.get(item["key"])
        if not entry:
            continue
        value = entry["값"]
        text = ("있어요" if value else "없어요") if item["type"] == "yesno" else f"{_number(value)}{item['unit']}"
        when = f"{WHO.get(entry['확인자'], '방문자')}가 {entry['확인일']}에 확인"
        if entry["오래됨"]:
            when += ". 1년이 지나 다시 확인이 필요해요"
        lines.append(f'<div><dt>{escape(item["label"])}</dt><dd>{escape(text)}<br /><span class="sub">{escape(when)}</span></dd></div>')
    if not lines:
        return "", set()
    return f"<h2>직접 재서 확인한 정보</h2><dl>{''.join(lines)}</dl>", set(found)


def render_place(row: dict[str, Any], checks: list[dict[str, Any]]) -> HTMLResponse:
    from server import _access_items

    path = f"/place/{row['content_id']}"
    name, address = row["title"], row["address"] or ""
    place = {"콘텐츠ID": row["content_id"], "이름": name, "주소": address}
    merge_checks(place, checks)
    measured, known = _measured(place)
    accessibility = row["accessibility"] if isinstance(row["accessibility"], dict) else {}
    items = _access_items(accessibility)

    public = "".join(
        f'<div><dt>{escape("휠체어 대여" if i["항목"] == "wheelchair" else i["이름"])}</dt>'
        f'<dd><b>{STATE_LABEL[i["상태"]]}</b><br />{escape(i["내용"])}</dd></div>' for i in items
    )
    missing = [i["label"] for i in STANDARD["items"] if i.get("core") and i["key"] not in known]
    region = region_of(address)
    body = [f"<h1>{escape(name)} 휠체어 이용 정보</h1>", f'<p class="sub">{escape(address)}</p>']
    if row.get("phone"):
        body.append(f"<p>전화: {escape(row['phone'])}</p>")
    body.append(f'<a class="go" href="/?{escape(urlencode({"region": name, "needs": "휠체어", "from": "place"}))}">'
                "내 휠체어 폭으로 확인하기</a>")
    body.append(measured)
    if public:
        body.append(f"<h2>공공데이터에 적힌 내용</h2><p class=\"sub\">{row['fetched']}에 받은 내용이에요. "
                    f"표시는 적힌 글을 읽어 나눈 것이라 현장과 다를 수 있어요.</p><dl>{public}</dl>")
    if missing:
        body.append("<h2>아직 직접 재지 못한 것</h2><p>" + escape(", ".join(missing)) +
                    "</p><p>모르는 정보는 이용할 수 있다고 표시하지 않아요.</p>")
    if region:
        body.append(f'<nav aria-label="같은 지역"><a href="{region_path(region)}">'
                    f"{escape(_region_name(region))}의 다른 곳 보기</a></nav>")
    summary = "직접 잰 문 폭과 턱 높이" if known else ", ".join(i["이름"] for i in items[:4])
    description = f"{name} 방문 전에 확인하세요. {summary or '접근성'} 정보와 아직 모르는 것을 함께 보여드려요."
    return _page(f"{name} 휠체어 이용 정보", description, path, "".join(body), index=bool(items or known),
                 other=f"/en{path}")


def _categories(places: list[dict[str, Any]]) -> list[str]:
    groups = {row["category"] for row in places}
    return [c for c in CATEGORY_ORDER if c in groups] + sorted(groups - set(CATEGORY_ORDER))


def _region_name(region: tuple[str, str]) -> str:
    return region[0] if region[1] == WHOLE else f"{region[0]} {region[1]}"


@router.get("/place/{content_id}")
def place_page(content_id: str) -> HTMLResponse:
    if not _is_content_id(content_id):
        return _not_found("/")
    path = f"/place/{content_id}"
    try:
        found = _load_place(content_id)
    except Exception:
        return _unavailable(path)
    return render_place(*found) if found else _not_found(path)


@router.get("/region")
def region_index_page() -> HTMLResponse:
    try:
        counts = Counter(row["region"] for row in place_index() if row["region"])
    except Exception:
        return _unavailable("/region")
    body = ["<h1>지역별 휠체어 이용 정보</h1><p>가실 지역을 고르세요. 숫자는 정보가 있는 장소 수예요.</p>"]
    for sido in sorted({region[0] for region in counts}):
        links = "".join(
            f'<li><a href="{region_path(region)}">{escape(sido if region[1] == WHOLE else region[1])} {count}곳</a></li>'
            for region, count in sorted(counts.items()) if region[0] == sido
        )
        body.append(f'<h2>{escape(sido)}</h2><ul class="list">{links}</ul>')
    return _page("지역별 휠체어 이용 정보", "전국 시군구의 숙소와 관광지에 적힌 휠체어 이용 정보를 지역별로 모았어요.",
                 "/region", "".join(body), index=bool(counts), other="/en/region")


@router.get("/region/{sido}/{sigungu}")
def region_page(sido: str, sigungu: str) -> HTMLResponse:
    region = (sido, sigungu)
    path = region_path(region)
    try:
        places = [row for row in place_index() if row["region"] == region]
    except Exception:
        return _unavailable("/region")
    if not places:
        return _not_found("/region")
    name = _region_name(region)
    query = escape(urlencode({"region": name, "needs": "휠체어", "from": "region"}))
    body = [f"<h1>{escape(name)} 휠체어 여행 정보</h1>",
            f"<p>공공데이터에 이용 정보가 적힌 {len(places)}곳이에요. 모두 휠체어로 갈 수 있다는 뜻은 아니에요. "
            "장소를 열어 무엇이 확인됐는지 봐 주세요.</p>",
            f'<a class="go" href="/?{query}">내 조건에 맞는 곳 찾기</a>']
    for category in _categories(places):
        links = "".join(f'<li><a href="/place/{quote(row["content_id"])}">{escape(row["title"])}</a></li>'
                        for row in places if row["category"] == category)
        body.append(f'<h2>{escape(category)}</h2><ul class="list">{links}</ul>')
    return _page(f"{name} 휠체어 여행 정보", f"{name}의 숙소, 관광지, 음식점 {len(places)}곳에 적힌 휠체어 이용 정보예요.",
                 path, "".join(body))


def _phone_from_abroad(phone: str) -> str:
    """0으로 시작하는 번호만 국가번호를 붙인다. 1588 같은 대표번호는 그대로 둔다."""
    return re.sub(r"(?<![\d-])0(\d{1,2})[-)\s]*(?=\d{3,4}-?\d{4})", r"+82-\1-", phone)


def render_place_en(row: dict[str, Any], checks: list[dict[str, Any]]) -> HTMLResponse:
    from server import _access_items

    path = f"/place/{row['content_id']}"
    name, address = row["title"], row["address"] or ""
    place = {"콘텐츠ID": row["content_id"], "이름": name, "주소": address}
    merge_checks(place, checks)
    found = place.get("실측") or {}
    items = _access_items(row["accessibility"] if isinstance(row["accessibility"], dict) else {})
    region = region_of(address)
    city = SIDO_EN[region[0]] if region else "Korea"

    body = [f'<h1>Wheelchair access at <span lang="ko">{escape(name)}</span>, {city}</h1>',
            f'<p class="sub" lang="ko">{escape(address)}</p>']
    if row.get("phone"):
        body.append(f"<p>Phone: {escape(_phone_from_abroad(row['phone']))}</p>")
    body.append("<p>If the venue only speaks Korean, the 1330 Korea Travel Helpline offers interpretation: "
                "1330 in Korea, +82-2-1330 from abroad.</p>")
    measured = []
    for item in STANDARD["items"]:
        entry = found.get(item["key"])
        if not entry:
            continue
        value = entry["값"]
        if item["type"] == "yesno":
            text = "Yes" if value else "No"
        else:
            text = f"{_number(value)} {item['unit']}"
            if item["unit"] == "cm":
                text += f" ({value / 2.54:.1f} in)"
        when = f"Checked by {WHO_EN.get(entry['확인자'], 'a visitor')} on {entry['확인일']}"
        if entry["오래됨"]:
            when += ". More than a year old, so please check again"
        measured.append(f'<div><dt>{escape(item["labelEn"])}</dt><dd>{escape(text)}<br /><span class="sub">{when}</span></dd></div>')
    if measured:
        body.append(f"<h2>Measured on site</h2><dl>{''.join(measured)}</dl>")
    if items:
        listed = "".join(
            f'<div><dt>{escape(ACCESS_EN.get(i["항목"], "Other"))}</dt><dd><b>{STATE_LABEL_EN[i["상태"]]}</b><br />'
            f'<span lang="ko">{escape(i["내용"])}</span></dd></div>' for i in items)
        body.append(f"<h2>From Korean public data</h2><p class=\"sub\">Received on {row['fetched']}. The Korean text is the original "
                    "listing. The English label is our reading of it, so conditions on site may differ.</p>"
                    f"<dl>{listed}</dl>")
    missing = [i["labelEn"] for i in STANDARD["items"] if i.get("core") and i["key"] not in found]
    if missing:
        body.append(f"<h2>Not measured yet</h2><p>{escape(', '.join(missing))}</p>"
                    "<p>We never show unknown information as accessible.</p>")
    if region:
        body.append(f'<nav aria-label="Same region"><a href="/en/region/{city.lower()}">More places in {city}</a></nav>')
    return _page(f"Wheelchair access at {name}, {city}",
                 f"Step, door and restroom information for {name} in {city}, Korea, including what is not known yet.",
                 f"/en{path}", "".join(body), index=bool(items or found), lang="en", other=path)


def _load_place(content_id: str) -> tuple[dict[str, Any], list[dict[str, Any]]] | None:
    rows = _rows("select content_id, title, category, address, phone, accessibility, "
                 "source_fetched_at::date as fetched from accessibility_places where content_id = %s", (content_id,))
    if not rows:
        return None
    return rows[0], approved_checks([{"콘텐츠ID": content_id, "이름": rows[0]["title"]}])


def _is_content_id(value: str) -> bool:
    return value.isascii() and value.isdigit() and len(value) <= 20


@router.get("/en/place/{content_id}")
def place_page_en(content_id: str) -> HTMLResponse:
    if not _is_content_id(content_id):
        return _not_found("/en/region", "en")
    try:
        found = _load_place(content_id)
    except Exception:
        return _unavailable("/en/region", "en")
    return render_place_en(*found) if found else _not_found("/en/region", "en")


@router.get("/en/region")
def region_index_page_en() -> HTMLResponse:
    try:
        counts = Counter(row["region"][0] for row in place_index() if row["region"])
    except Exception:
        return _unavailable("/en/region", "en")
    links = "".join(f'<li><a href="/en/region/{SIDO_EN[sido].lower()}">{SIDO_EN[sido]} ({count})</a></li>'
                    for sido, count in sorted(counts.items(), key=lambda pair: SIDO_EN[pair[0]]))
    body = ("<h1>Wheelchair access in Korea</h1><p>Step, door and restroom information for hotels, attractions and "
            "restaurants. We tell you what is measured, what is only listed, and what nobody has checked yet.</p>"
            f'<ul class="list">{links}</ul>')
    return _page("Wheelchair access in Korea by region",
                 "Wheelchair access information for hotels, attractions and restaurants across Korea.",
                 "/en/region", body, index=bool(counts), lang="en", other="/region")


@router.get("/en/region/{slug}")
def region_page_en(slug: str) -> HTMLResponse:
    sido = SIDO_BY_SLUG.get(slug)
    if not sido:
        return _not_found("/en/region", "en")
    try:
        places = [row for row in place_index() if row["region"] and row["region"][0] == sido]
    except Exception:
        return _unavailable("/en/region", "en")
    if not places:
        return _not_found("/en/region", "en")
    city = SIDO_EN[sido]
    body = [f"<h1>Wheelchair access in {city}, Korea</h1><p>{len(places)} places with access information. "
            "Being listed does not mean a place is wheelchair accessible. Open it to see what is known.</p>"]
    for category in _categories(places):
        links = "".join(f'<li><a href="/en/place/{quote(row["content_id"])}" lang="ko">{escape(row["title"])}</a></li>'
                        for row in places if row["category"] == category)
        body.append(f'<h2>{escape(CATEGORY_EN.get(category, "Other"))}</h2><ul class="list">{links}</ul>')
    return _page(f"Wheelchair access in {city}, Korea",
                 f"Wheelchair access information for {len(places)} hotels, attractions and restaurants in {city}, Korea.",
                 f"/en/region/{slug}", "".join(body), lang="en")


@router.get("/sitemap.xml")
def sitemap() -> Response:
    try:
        places = place_index()
    except Exception:
        return PlainTextResponse("temporarily unavailable", status_code=503, headers={"Retry-After": "300"})
    regions = sorted({row["region"] for row in places if row["region"]})
    urls = ["/", "/region", "/en/region", *(region_path(region) for region in regions),
            *(f"/en/region/{SIDO_EN[sido].lower()}" for sido in sorted({region[0] for region in regions}))]
    entries = [f"<url><loc>{escape(WEB_BASE_URL + url)}</loc></url>" for url in urls]
    entries += [f"<url><loc>{WEB_BASE_URL}{prefix}/place/{quote(row['content_id'])}</loc>"
                f"<lastmod>{row['fetched']}</lastmod></url>"
                for row in places[:(SITEMAP_LIMIT - len(urls)) // 2] for prefix in ("", "/en")]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(entries) + "</urlset>")
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})


@router.get("/robots.txt")
def robots() -> PlainTextResponse:
    return PlainTextResponse(f"User-agent: *\nAllow: /\nSitemap: {WEB_BASE_URL}/sitemap.xml\n")
