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

from . import rewards
from .field_store import approved_checks, merge_checks
from .measurements import STANDARD
from .report_store import _db_conn

router = APIRouter(include_in_schema=False)

WEB_BASE_URL = os.getenv("WEB_BASE_URL", "https://clearroute-web.bsfire1237.workers.dev").rstrip("/")
CONTENT_SECURITY_POLICY = (
    "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# 시설 홈페이지에 붙이는 안내만 다른 사이트 안에서 열리게 한다.
EMBED_POLICY = CONTENT_SECURITY_POLICY.replace("frame-ancestors 'none'", "frame-ancestors *")
INDEX_TTL_SECONDS = 3600
LIST_LIMIT = 300  # 한 번에 비교할 장소 수. 넘으면 전체 수를 함께 알려 숨기지 않는다.
SITEMAP_LIMIT = 50_000  # 사이트맵 파일 하나에 담을 수 있는 주소 수
WHOLE = "전체"  # 시군구가 없는 세종에 쓴다.
CATEGORY_ORDER = ("숙박", "관광지", "문화시설", "음식점", "레포츠", "쇼핑")
STATE_LABEL = {"available": "✓ 이용할 수 있다고 적혀 있어요", "limited": "△ 일부만 되거나 불편이 있어요",
               "unavailable": "✕ 이용하기 어렵다고 적혀 있어요", "unknown": "? 뜻이 분명하지 않아요"}
WHO = {"surveyor": "조사원", "visitor": "방문자", "facility": "시설"}

STATE_LABEL_EN = {"available": "✓ Listed as available", "limited": "△ Partly available or with difficulty",
                  "unavailable": "✕ Listed as difficult or not available", "unknown": "? Not clear from the listing"}
WHO_KO = {"surveyor": "조사원이", "visitor": "방문자가", "facility": "시설이"}
# 조사원이 잰 값은 '조사원'이라는 말로 충분하므로 방문자 값에만 붙인다.
LEVEL = {"confirmed": ". 두 사람 이상의 값이 맞아요", "single": ". 한 사람만 확인했어요",
         "conflict": ". 사람마다 값이 달라 다시 확인하고 있어요"}
LEVEL_EN = {"confirmed": ". Two or more people measured the same", "single": ". Measured by one person so far",
            "conflict": ". People measured different values, so we are checking again"}
WHO_EN = {"surveyor": "a trained surveyor", "visitor": "a visitor", "facility": "the venue"}
ACCESS_EN = {
    "wheelchair": "Wheelchair rental", "exit": "Main entrance", "publictransport": "Getting there by public transport",
    "parking": "Accessible parking", "restroom": "Accessible restroom", "elevator": "Elevator",
    "helpdog": "Assistance dogs", "braileblock": "Tactile paving", "guidehuman": "Staff assistance",
    "audioguide": "Audio guide", "bigprint": "Large print", "braile": "Braille materials", "stroller": "Stroller rental",
    "lactationroom": "Nursing room", "babysparechair": "High chair", "signguide": "Sign language guide",
    "videoguide": "Video guide", "brailepromotion": "Braille signs or leaflets", "guidesystem": "Wayfinding aids",
    "route": "Path to the entrance", "promotion": "Accessible leaflets",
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

def _level(entry: dict[str, Any], lang: str = "ko") -> str:
    if entry["확인자"] != "visitor" or entry["오래됨"]:
        return ""
    return (LEVEL_EN if lang == "en" else LEVEL).get(entry.get("확인정도", ""), "")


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
    '<nav aria-label="바로가기"><a href="/region">지역별로 보기</a><a href="/report">재서 제보하기</a><a href="/terms">이용약관</a>'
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
textarea {{ width: 100%; padding: 12px; border: 1px solid #b0b8c1; border-radius: 12px; font: 16px/1.5 monospace; }}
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
        when = f"{entry['확인일']}에 {WHO_KO.get(entry['확인자'], '방문자가')} 확인{_level(entry)}"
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
    body.append(f'<nav aria-label="시설 운영자"><a href="{path}/manage">이 시설을 운영하세요? 정보 관리하기</a></nav>')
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
        when = f"Checked by {WHO_EN.get(entry['확인자'], 'a visitor')} on {entry['확인일']}{_level(entry, 'en')}"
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


def _value_text(item: dict[str, Any], value: Any, lang: str) -> str:
    if item["type"] == "yesno":
        return ("Yes" if value else "No") if lang == "en" else ("있어요" if value else "없어요")
    if lang == "en":
        inches = f" ({value / 2.54:.1f} in)" if item["unit"] == "cm" else ""
        return f"{_number(value)} {item['unit']}{inches}"
    return f"{_number(value)}{item['unit']}"


def render_embed(row: dict[str, Any], checks: list[dict[str, Any]], lang: str = "ko") -> HTMLResponse:
    """시설 홈페이지에 붙이는 작은 안내. 시설이 좋은 값만 골라 보여줄 수 없도록 꼭 확인할 항목을 모두 적는다."""
    english = lang == "en"
    place = {"콘텐츠ID": row["content_id"], "이름": row["title"], "주소": row["address"] or ""}
    merge_checks(place, checks)
    found = place.get("실측") or {}
    who = WHO_EN if english else WHO
    lines = []
    for item in STANDARD["items"]:
        entry = found.get(item["key"])
        if not entry and not item.get("core"):
            continue
        label = escape(item["labelEn"] if english else item["label"])
        if not entry:
            text, when = ("Not measured yet" if english else "아직 몰라요"), ""
        else:
            text = _value_text(item, entry["값"], lang)
            if entry["확인정도"] == "conflict":
                text = "Being checked again" if english else "다시 확인하고 있어요"
            when = (f"{entry['확인일']}, by {who.get(entry['확인자'], 'a visitor')}" if english
                    else f"{entry['확인일']} {who.get(entry['확인자'], '방문자')} 확인")
            if entry["오래됨"]:
                when += ", check again" if english else ", 다시 확인 필요"
        lines.append(f"<div><dt>{label}</dt><dd><b>{escape(text)}</b> <small>{escape(when)}</small></dd></div>")
    title = "Wheelchair access" if english else "휠체어 이용 정보"
    full = f"{WEB_BASE_URL}{'/en' if english else ''}/place/{row['content_id']}"
    more = "See everything on StepFree Trip" if english else "스텝프리 트립에서 전체 보기"
    html = f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex" /><title>{escape(row['title'])} {title}</title>
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 16px; color: #191f28; background: #fff; font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", sans-serif; word-break: keep-all; overflow-wrap: anywhere; }}
h1 {{ margin: 0 0 8px; font-size: 18px; }}
dl {{ margin: 0; }}
dl > div {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 16px; padding: 8px 0; border-top: 1px solid #d1d6db; }}
dd {{ margin: 0; }}
small {{ color: #4e5968; font-size: 14px; }}
a {{ display: inline-flex; align-items: center; min-height: 44px; color: #1b64da; }}
</style></head><body><main>
<h1><span lang="ko">{escape(row['title'])}</span> {title}</h1>
<dl>{''.join(lines)}</dl>
<a href="{escape(full)}" target="_blank" rel="noopener">{more}</a>
</main></body></html>"""
    return HTMLResponse(html, headers={"Cache-Control": "public, max-age=3600", "Content-Security-Policy": EMBED_POLICY})


def render_manage(row: dict[str, Any], checks: list[dict[str, Any]]) -> HTMLResponse:
    """시설 운영자가 무엇을 재야 하는지 보고, 재서 보내고, 자기 홈페이지에 붙이는 곳."""
    content_id, name, address = row["content_id"], row["title"], row["address"] or ""
    place = {"콘텐츠ID": content_id, "이름": name, "주소": address}
    merge_checks(place, checks)
    found = place.get("실측") or {}
    core = [item for item in STANDARD["items"] if item.get("core")]
    done = [item for item in core if item["key"] in found and not found[item["key"]]["오래됨"]]
    stale = [item for item in STANDARD["items"] if (found.get(item["key"]) or {}).get("오래됨")]
    missing = [item for item in core if item["key"] not in found]

    def todo(items: list[dict[str, Any]]) -> str:
        return "<dl>" + "".join(f'<div><dt>{escape(item["label"])}</dt><dd>{escape(item["how"])}</dd></div>'
                                for item in items) + "</dl>"

    send = escape("/?" + urlencode({"measure": content_id, "name": name, "address": address, "by": "facility"}))
    body = [f"<h1>{escape(name)} 정보 관리</h1>",
            f"<p>손님이 가장 먼저 확인하는 {len(core)}가지 중 <b>{len(done)}가지</b>가 확인됐어요.</p>"]
    if missing:
        body.append("<h2>아직 재지 않은 것</h2>" + todo(missing))
    if stale:
        body.append("<h2>1년이 지나 다시 재야 하는 것</h2>" + todo(stale))
    body.append(f'<a class="go" href="{send}">재서 보내기</a>'
                "<p>줄자와 휴대폰만 있으면 돼요. 사람이 확인한 뒤에 공개하고, 시설이 알려준 값이라고 함께 적어요. "
                "좁거나 턱이 있어도 그대로 적어 주세요. 미리 알면 손님이 헛걸음하지 않아요.</p>")
    body.append("<h2>우리 홈페이지에 붙이기</h2><p>아래 글을 복사해 홈페이지에 넣으세요. "
                "정보가 바뀌면 붙인 곳도 하루 안에 바뀌어요.</p>")
    for label, prefix, title in (("한국어", "", f"{name} 휠체어 이용 정보"), ("영어", "/en", f"Wheelchair access at {name}")):
        code = (f'<iframe src="{WEB_BASE_URL}{prefix}/embed/place/{content_id}" title="{escape(title)}" '
                'width="100%" height="480" style="border:1px solid #d1d6db;border-radius:12px" loading="lazy"></iframe>')
        body.append(f'<p><label for="code{prefix[1:]}"><b>{label} 안내</b></label></p>'
                    f'<textarea id="code{prefix[1:]}" rows="6" readonly>{escape(code)}</textarea>'
                    f'<p><a class="go" href="{prefix}/embed/place/{content_id}">{label} 안내 미리 보기</a></p>')
    body.append("<p>확인되지 않은 항목은 '아직 몰라요'로 보이고, 불리한 값만 골라 숨길 수는 없어요.</p>"
                f'<nav><a href="/place/{content_id}">손님이 보는 페이지로 가기</a></nav>')
    page = _page(f"{name} 정보 관리", f"{name}의 휠체어 이용 정보를 재서 보내고 홈페이지에 붙이세요.",
                 f"/place/{content_id}/manage", "".join(body), index=False)
    page.headers["Cache-Control"] = "no-store"  # 보낸 값이 승인되면 바로 보이게 한다.
    return page


def _facility_page(content_id: str, render: Any, lang: str = "ko") -> HTMLResponse:
    home = "/en/region" if lang == "en" else "/"
    if not _is_content_id(content_id):
        return _not_found(home, lang)
    try:
        found = _load_place(content_id)
    except Exception:
        return _unavailable(home, lang)
    return render(*found) if found else _not_found(home, lang)


@router.get("/place/{content_id}/manage")
def manage_page(content_id: str) -> HTMLResponse:
    return _facility_page(content_id, render_manage)


@router.get("/embed/place/{content_id}")
def embed_page(content_id: str) -> HTMLResponse:
    return _facility_page(content_id, render_embed)


@router.get("/en/embed/place/{content_id}")
def embed_page_en(content_id: str) -> HTMLResponse:
    return _facility_page(content_id, lambda row, checks: render_embed(row, checks, "en"), "en")


def list_places(city: str, category: str) -> dict[str, Any]:
    """영어 찾기 화면이 쓰는 목록. 이용자의 휠체어 치수는 받지 않고, 비교는 화면이 기기 안에서 한다."""
    from server import _access_items

    sido = SIDO_BY_SLUG[city]
    ids = [row["content_id"] for row in place_index()
           if row["region"] and row["region"][0] == sido and row["category"] == category]
    rows = _rows("select content_id, title, address, phone, accessibility from accessibility_places "
                 "where content_id = any(%s)", (ids,)) if ids else []
    places = []
    for row in rows:
        items = _access_items(row["accessibility"] if isinstance(row["accessibility"], dict) else {})
        places.append({"콘텐츠ID": row["content_id"], "이름": row["title"], "주소": row["address"] or "",
                       "전화": _phone_from_abroad(row["phone"] or ""), "시설상태": items})
    checks = _rows("select content_id, place_name_normalized, address, contributor, checked_on, measurements, "
                   "reporter_key, user_key from field_checks where status = 'approved' and content_id = any(%s)", (ids,)) if ids else []
    for place in places:
        merge_checks(place, [check for check in checks if check["content_id"] == place["콘텐츠ID"]])
    places.sort(key=lambda p: (-len(p.get("실측") or {}), -len(p["시설상태"]), p["이름"]))
    return {"total": len(places), "places": places[:LIST_LIMIT]}


REPORT_LIST_LIMIT = 60


def _report_intro() -> str:
    program = rewards.program()
    won = program["rewardWon"]
    pay = (f"<p><b>검수를 통과한 제보 한 건에 {won:,}원</b>을 드려요. 한 곳에 {program['perPlace']}명까지, "
           f"한 사람이 한 달에 {program['perMonth']}건까지 받을 수 있어요. 갈 수 있는 곳이든 아니든 금액은 같아요.</p>"
           if won else "<p>지금은 리워드 없이 제보를 받고 있어요.</p>")
    return (pay + "<h2>이렇게 재요</h2><ul>"
            "<li>입구 턱 높이, 출입문 폭, 화장실 문 폭을 줄자로 재요.</li>"
            f"<li>줄자 눈금이 보이는 사진을 {program['minPhotos']}장 이상 찍어요. 얼굴과 차 번호는 나오지 않게 해 주세요.</li>"
            "<li>주차 구역, 경사로, 엘리베이터, 장애인 화장실이 있는지 확인해요.</li>"
            "<li>운영하는 곳에 방해되지 않게, 들어가도 되는 곳에서만 재요.</li></ul>"
            "<p>사람이 사진과 값을 확인한 뒤에 공개해요. 서로 다른 두 사람의 값이 맞으면 확인이 끝나요.</p>")


@router.get("/report")
def report_index_page() -> HTMLResponse:
    try:
        rows = place_index()
    except Exception:
        return _unavailable("/report")
    count = Counter(row["region"][0] for row in rows if row["region"])
    links = "".join(f'<li><a href="/report/{slug}">{escape(sido)}</a></li>'
                    for slug, sido in SIDO_BY_SLUG.items() if count[sido])
    return _page("여행지 턱과 문 폭 제보하기", "여행지의 입구 턱과 문 폭을 재서 알려 주세요.", "/report",
                 "<h1>여행지의 턱과 문 폭을 재서 알려 주세요</h1>"
                 "<p>휠체어로 갈 수 있는지는 숫자를 알아야 정할 수 있어요. 가까운 곳부터 도와주세요.</p>"
                 + _report_intro() + f'<h2>어느 지역인가요?</h2><ul class="list">{links}</ul>')


@router.get("/report/{slug}")
def report_region_page(slug: str) -> HTMLResponse:
    """제보가 필요한 곳. 한 사람만 확인한 곳을 먼저 보여 확인을 끝낸다."""
    sido, path = SIDO_BY_SLUG.get(slug), f"/report/{quote(slug)}"
    if not sido:
        return _not_found(path)
    try:
        rows = {row["content_id"]: row for row in place_index() if row["region"] and row["region"][0] == sido}
        checks = _rows("select content_id, place_name_normalized, address, contributor, checked_on, measurements, "
                       "reporter_key, user_key from field_checks where status = 'approved' and content_id = any(%s)",
                       (list(rows),))
    except Exception:
        return _unavailable(path)
    waiting: dict[int, list[str]] = {0: [], 1: []}
    for content_id, row in rows.items():
        place = {"콘텐츠ID": content_id, "이름": row["title"], "주소": row["address"] or ""}
        merge_checks(place, [check for check in checks if check["content_id"] == content_id])
        found = place.get("실측") or {}
        done = [key for key in rewards.REWARD_KEYS
                if key in found and not found[key]["오래됨"] and found[key]["확인정도"] == "confirmed"]
        if len(done) == len(rewards.REWARD_KEYS):
            continue
        link = escape("/?" + urlencode({"measure": content_id, "name": row["title"], "address": row["address"] or ""}))
        waiting[0 if found else 1].append(
            f'<li><a href="{link}">{escape(row["title"])}</a>'
            f'<br /><span class="sub">{escape(row["category"] or "")} · {escape(row["address"] or "")}</span></li>')
    body = [f"<h1>{escape(sido)}에서 확인이 필요한 곳</h1><p>장소를 누르면 재서 보내는 화면이 열려요.</p>"]
    for order, title in ((0, "한 번 더 확인이 필요한 곳"), (1, "아직 아무도 재지 않은 곳")):
        items = waiting[order]
        if items:
            more = f"<p>모두 {len(items):,}곳 중 {REPORT_LIST_LIMIT}곳을 보여드려요.</p>" if len(items) > REPORT_LIST_LIMIT else ""
            body.append(f'<h2>{title}</h2>{more}<ul class="list">{"".join(items[:REPORT_LIST_LIMIT])}</ul>')
    if not (waiting[0] or waiting[1]):
        body.append("<p>지금은 확인이 필요한 곳이 없어요.</p>")
    body.append(_report_intro() + '<nav><a href="/report">다른 지역 보기</a></nav>')
    return _page(f"{sido} 제보가 필요한 곳", f"{sido}에서 턱과 문 폭을 재야 하는 여행지예요.", path, "".join(body), index=False)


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
            '<a class="go" href="/en/find">Check places against your wheelchair size</a>'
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
            "Being listed does not mean a place is wheelchair accessible. Open it to see what is known.</p>"
            f'<a class="go" href="/en/find?city={slug}">Check places against your wheelchair size</a>']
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
    urls = ["/", "/region", "/en/region", "/en/find", "/report", *(region_path(region) for region in regions),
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
