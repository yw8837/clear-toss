# -*- coding: utf-8 -*-
"""클리어루트 — 공공 API 래퍼 (무장애여행 / 카카오맵)
※ 공모전 임시 키. 배포 시 환경변수로 분리할 것."""
import os, threading, time, requests
from collections import OrderedDict

# 외부 공공 API에 한 번에 보낼 수 있는 요청 수를 제한한다.
# 제한이 없으면 사용자 요청이 겹칠 때 상류가 먼저 지쳐 빈 결과가 돌아온다.
# 조금 기다리더라도 각 호출을 끝까지 마치는 편이 결과가 정확하다.
_MAX_UPSTREAM_CALLS = int(os.environ.get("UPSTREAM_CONCURRENCY", "6"))
_upstream_gate = threading.Semaphore(_MAX_UPSTREAM_CALLS)

# 장소 접근성은 DB에서 읽고, 아래 값들은 날씨·지도 같은 보조 정보에만 쓴다.
# 외부가 느려도 핵심 결과를 수십 초 동안 붙잡지 않도록 제한한다.
_SECONDARY_TIMEOUT = float(os.environ.get("SECONDARY_API_TIMEOUT", "5"))
_WEATHER_TIMEOUT = float(os.environ.get("WEATHER_API_TIMEOUT", "5"))
_WEATHER_CACHE_TTL = int(os.environ.get("WEATHER_CACHE_TTL", "900"))
_WEATHER_CACHE_MAX = int(os.environ.get("WEATHER_CACHE_MAX", "500"))
_weather_cache: "OrderedDict[tuple[int, int, str], tuple[float, dict]]" = OrderedDict()
_weather_lock = threading.Lock()

# 배포 시 환경변수로 주입(코드 노출 방지). 미설정 시 로컬 기본값(공모전 임시키).
# 키는 환경변수에서만 읽는다. 소스에 적어 두면 저장소 이력에 남아 그대로 유출된다.
DATA_KEY = os.environ.get("DATA_KEY", "").strip()      # 한국관광공사 무장애 여행정보
KAKAO_KEY = os.environ.get("KAKAO_KEY", "").strip()    # 카카오맵
SOOYU_KEY = os.environ.get("SOOYU_KEY", "").strip()    # 수유정보알리미

BARRIER = "https://apis.data.go.kr/B551011/KorWithService2"   # 무장애 여행정보

AREA = {"서울":1,"서울특별시":1, "인천":2,"인천광역시":2, "대전":3,"대전광역시":3,
        "대구":4,"대구광역시":4, "광주":5,"광주광역시":5, "부산":6,"부산광역시":6,
        "울산":7,"울산광역시":7, "세종":8,"세종특별자치시":8,
        "경기":31,"경기도":31, "강원":32,"강원도":32,"강원특별자치도":32,
        "충북":33,"충청북도":33, "충남":34,"충청남도":34,"충청도":34,
        "경북":35,"경상북도":35, "경남":36,"경상남도":36,"경상도":36,
        "전북":37,"전라북도":37,"전북특별자치도":37, "전남":38,"전라남도":38,"전라도":38,
        "제주":39,"제주도":39,"제주특별자치도":39}
CTYPE = {"관광지":12,"문화시설":14,"행사":15,"여행코스":25,"레포츠":28,"숙박":32,"쇼핑":38,"음식점":39}

def _get(url, params):
    p = {"serviceKey":DATA_KEY,"MobileOS":"ETC","MobileApp":"clearroute","_type":"json", **params}
    for attempt in range(2):   # 일시 timeout/오류 시 1회 재시도 (data.go.kr 불안정 대비)
        try:
            with _upstream_gate:
                r = requests.get(url, params=p, timeout=15)
            body = r.json()["response"]["body"]
            items = body.get("items")
            rows = items.get("item", []) if items else []
            if isinstance(rows, dict):  # 1건이면 dict로 옴 → list 통일
                rows = [rows]
            return rows, int(body.get("totalCount", 0) or 0)
        except Exception:
            continue
    return [], 0   # 2회 다 실패 → 빈 결과 (호출 하나가 전체 추천을 죽이지 않도록)

class UpstreamError(RuntimeError):
    """공공 API가 결과를 주지 못했다. '결과가 0건'과 구분하기 위해 쓴다."""


def get_strict(url, params):
    """_get과 같지만 실패를 빈 결과로 바꾸지 않고 알린다. 적재 도구가 쓴다.

    실패를 '정보 없음'으로 저장하면 이미 가진 접근성 정보가 지워지기 때문이다.
    """
    p = {"serviceKey":DATA_KEY,"MobileOS":"ETC","MobileApp":"clearroute","_type":"json", **params}
    for attempt in range(2):
        try:
            with _upstream_gate:
                r = requests.get(url, params=p, timeout=15)
            response = r.json()["response"]
            code = str(response["header"]["resultCode"])
            if code != "0000":
                raise UpstreamError(f"resultCode {code}")
            body = response["body"]
            items = body.get("items")
            rows = items.get("item", []) if items else []
            return ([rows] if isinstance(rows, dict) else rows), int(body.get("totalCount", 0) or 0)
        except Exception as exc:
            # 주소에 키가 들어 있으므로 원래 예외 문구를 그대로 넘기지 않는다.
            reason = str(exc) if isinstance(exc, UpstreamError) else type(exc).__name__
    raise UpstreamError(reason) from None


def search_places(area, content_type="관광지", rows=20, page=1):
    """지역의 무장애 장소 목록 (관광지/음식점/숙박 등)"""
    items, total = _get(f"{BARRIER}/areaBasedList2", {
        "areaCode": AREA.get(area, area),
        "contentTypeId": CTYPE.get(content_type, content_type),
        "numOfRows": rows, "pageNo": page, "arrange":"A"})
    return [{"id":i.get("contentid"), "type":i.get("contenttypeid"),
             "title":i.get("title"), "addr":i.get("addr1"),
             "mapx":i.get("mapx"), "mapy":i.get("mapy"),
             "image":i.get("firstimage"), "tel":i.get("tel")} for i in items], total

def changed_places(since, page_size=100):
    """since(YYYYMMDD) 이후 바뀐 무장애 장소. 최근에 바뀐 것부터 받다가 그 전 날짜가 나오면 멈춘다."""
    page = 1
    while True:
        items, total = get_strict(f"{BARRIER}/areaBasedSyncList2", {
            "numOfRows": page_size, "pageNo": page, "arrange": "C"})   # C = 수정일순
        for i in items:
            if str(i.get("modifiedtime") or "")[:8] < since:
                return
            yield {"id": i.get("contentid"), "type": i.get("contenttypeid"),
                   "title": i.get("title"), "addr": i.get("addr1"),
                   "mapx": i.get("mapx"), "mapy": i.get("mapy"),
                   "image": i.get("firstimage"), "tel": i.get("tel"),
                   "hidden": str(i.get("showflag", "1")) == "0"}
        if not items or page * page_size >= total:
            return
        page += 1


def geocode(region):
    """지역명 → 좌표(경도x, 위도y). '강원'·'강릉'·'해운대' 등 시도/시군구/지명 모두 인식."""
    centers = {
        "서울":"서울특별시청", "서울특별시":"서울특별시청",
        "부산":"부산광역시청", "부산광역시":"부산광역시청",
        "대구":"대구광역시청", "대구광역시":"대구광역시청",
        "인천":"인천광역시청", "인천광역시":"인천광역시청",
        "광주":"광주광역시청", "광주광역시":"광주광역시청",
        "대전":"대전광역시청", "대전광역시":"대전광역시청",
        "울산":"울산광역시청", "울산광역시":"울산광역시청",
        "세종":"세종특별자치시청", "세종특별자치시":"세종특별자치시청",
        "경기":"경기도청", "경기도":"경기도청",
        "강원":"강원특별자치도청", "강원도":"강원특별자치도청", "강원특별자치도":"강원특별자치도청",
        "충북":"충청북도청", "충청북도":"충청북도청", "충남":"충청남도청", "충청남도":"충청남도청",
        "전북":"전북특별자치도청", "전라북도":"전북특별자치도청", "전북특별자치도":"전북특별자치도청",
        "전남":"전라남도청", "전라남도":"전라남도청", "경북":"경상북도청", "경상북도":"경상북도청",
        "경남":"경상남도청", "경상남도":"경상남도청",
        "제주":"제주특별자치도청", "제주도":"제주특별자치도청", "제주특별자치도":"제주특별자치도청",
    }
    r = kakao_search(centers.get((region or "").strip(), region), 1)
    return (r[0]["x"], r[0]["y"]) if r else (None, None)

def search_by_keyword(keyword, rows=10):
    """무장애여행 데이터에서 특정 목적지명으로 관광 콘텐츠를 찾는다.

    contentTypeId를 주지 않아 관광지·문화시설 등 모든 관광 콘텐츠 유형을 함께 검색한다.
    """
    items, total = _get(f"{BARRIER}/searchKeyword2", {
        "keyword": keyword,
        "numOfRows": rows,
        "pageNo": 1,
        "arrange": "A",
    })
    return [
        {
            "id": i.get("contentid"),
            "type": i.get("contenttypeid"),
            "title": i.get("title"),
            "addr": i.get("addr1"),
            "mapx": i.get("mapx"),
            "mapy": i.get("mapy"),
            "image": i.get("firstimage"),
            "tel": i.get("tel"),
            "dist": 0,
        }
        for i in items
    ], total


def search_by_location(mapx, mapy, content_type="관광지", radius=10000, rows=20):
    """좌표 반경 내 무장애 장소(거리순). 근접 필터 — 흩어짐·택시비 해결 핵심."""
    items, total = _get(f"{BARRIER}/locationBasedList2", {
        "mapX": mapx, "mapY": mapy, "radius": radius,
        "contentTypeId": CTYPE.get(content_type, content_type),
        "numOfRows": rows, "arrange": "E"})   # E = 거리순
    out = []
    for i in items:
        try: dist = int(float(i.get("dist") or 0))
        except (TypeError, ValueError): dist = 0
        out.append({"id":i.get("contentid"), "title":i.get("title"), "addr":i.get("addr1"),
                    "mapx":i.get("mapx"), "mapy":i.get("mapy"), "image":i.get("firstimage"),
                    "tel":i.get("tel"), "dist":dist})
    return out, total

def accessibility_detail(content_id, strict=False):
    """장소의 무장애 접근성 상세 (휠체어·장애인화장실·주차·시각장애견 등)"""
    items, _ = (get_strict if strict else _get)(f"{BARRIER}/detailWithTour2", {"contentId": content_id})
    it = items[0] if items else {}
    skip = {"contentid","serviceid","cpyrhtDivCd"}
    return {k:v for k,v in it.items() if v and str(v).strip() and k not in skip}

def kakao_search(query, size=5):
    """카카오맵 키워드 장소검색 (좌표·주소).

    지도 보조 정보가 늦어도 핵심 접근성 결과를 막지 않도록 짧게 끝낸다.
    """
    try:
        r = requests.get("https://dapi.kakao.com/v2/local/search/keyword.json",
            headers={"Authorization": f"KakaoAK {KAKAO_KEY}"},
            params={"query": query, "size": size}, timeout=_SECONDARY_TIMEOUT)
        docs = r.json().get("documents", [])
    except Exception:
        return []
    return [{"name":d["place_name"], "addr":d.get("road_address_name") or d.get("address_name"),
             "x":d["x"], "y":d["y"]} for d in docs]

def kakao_nearby(x, y, query=None, code=None, radius=5000, size=3):
    """좌표 주변 검색 (교통허브 등). code=SW8(지하철역) 또는 query=키워드('기차역','터미널')."""
    base = "https://dapi.kakao.com/v2/local/search/"
    if code:
        url = base + "category.json"; params = {"category_group_code": code}
    else:
        url = base + "keyword.json"; params = {"query": query}
    params.update({"x": x, "y": y, "radius": radius, "size": size, "sort": "distance"})
    try:
        r = requests.get(url, headers={"Authorization": f"KakaoAK {KAKAO_KEY}"}, params=params, timeout=_SECONDARY_TIMEOUT)
        docs = r.json().get("documents", [])
    except Exception:
        return []
    return [{"name": d["place_name"], "dist_m": int(d.get("distance") or 0),
             "phone": d.get("phone"), "addr": d.get("road_address_name") or d.get("address_name"),
             "x": d.get("x"), "y": d.get("y")} for d in docs]

def get_directions(origin, dest):
    """카카오 자동차 길찾기. origin/dest = {x, y} (경도, 위도). 거리·시간·택시요금."""
    try:
        r = requests.get("https://apis-navi.kakaomobility.com/v1/directions",
            headers={"Authorization": f"KakaoAK {KAKAO_KEY}"},
            params={"origin": f"{origin['x']},{origin['y']}",
                    "destination": f"{dest['x']},{dest['y']}"}, timeout=10)
        s = r.json()["routes"][0]["summary"]
        return {"거리_m": s["distance"], "소요_분": round(s["duration"]/60),
                "택시요금_원": s.get("fare", {}).get("taxi")}
    except Exception:
        return {"안내": "경로를 계산하지 못했습니다."}


# ── 수유실 (수유정보알리미) ──
# 수유실 API는 시도 약칭(경남/서울 등)을 기대 — 풀네임('경상남도')은 매칭 안 됨
SIDO_SHORT = {"서울특별시":"서울","부산광역시":"부산","대구광역시":"대구","인천광역시":"인천",
              "광주광역시":"광주","대전광역시":"대전","울산광역시":"울산","세종특별자치시":"세종",
              "경기도":"경기","강원특별자치도":"강원","강원도":"강원","충청북도":"충북","충청남도":"충남",
              "전라북도":"전북","전북특별자치도":"전북","전라남도":"전남","경상북도":"경북","경상남도":"경남",
              "제주특별자치도":"제주","제주도":"제주"}
def nursing_rooms(sido, sigungu="", limit=30):
    """지역의 수유실 목록(좌표 포함). sido=zoneName(약칭 변환), sigungu=cityName. 거리 정렬 위해 넉넉히 반환."""
    sido = SIDO_SHORT.get(sido, sido)
    try:
        r = requests.get("https://sooyusil.com/api/nursingRoomJSON.do",
            params={"confirmApiKey": SOOYU_KEY, "zoneName": sido, "cityName": sigungu}, timeout=10)
        rooms = r.json().get("roomList", [])
    except Exception:
        return []
    out = []
    for x in rooms[:limit]:
        try: lat, lon = float(x.get("gpsLat")), float(x.get("gpsLong"))
        except (TypeError, ValueError): lat, lon = None, None
        out.append({"이름": x.get("roomName"), "주소": x.get("address"),
                    "전화": x.get("managerTelNo"), "종류": x.get("roomTypeName"),
                    "위치": x.get("location"), "아빠이용": x.get("fatherUseNm"),
                    "위도": lat, "경도": lon})
    return out


# ── 기상청 단기예보 ──
import math, datetime
WEATHER = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0"

def latlon_to_grid(lat, lon):
    """위경도 → 기상청 LCC 격자(nx, ny)"""
    RE, GRID, SLAT1, SLAT2, OLON, OLAT, XO, YO = 6371.00877, 5.0, 30.0, 60.0, 126.0, 38.0, 43, 136
    DEG = math.pi / 180.0
    re = RE / GRID; slat1 = SLAT1*DEG; slat2 = SLAT2*DEG; olon = OLON*DEG; olat = OLAT*DEG
    sn = math.tan(math.pi*0.25 + slat2*0.5) / math.tan(math.pi*0.25 + slat1*0.5)
    sn = math.log(math.cos(slat1)/math.cos(slat2)) / math.log(sn)
    sf = math.tan(math.pi*0.25 + slat1*0.5); sf = (sf**sn) * math.cos(slat1) / sn
    ro = math.tan(math.pi*0.25 + olat*0.5); ro = re*sf / (ro**sn)
    ra = math.tan(math.pi*0.25 + lat*DEG*0.5); ra = re*sf / (ra**sn)
    theta = lon*DEG - olon
    if theta > math.pi: theta -= 2*math.pi
    if theta < -math.pi: theta += 2*math.pi
    theta *= sn
    return int(ra*math.sin(theta) + XO + 0.5), int(ro - ra*math.cos(theta) + YO + 0.5)

def get_weather(lat, lon, target_date=None):
    """좌표의 단기예보(최대 3일).

    날씨는 실시간 보조 정보다. 같은 격자·날짜 요청이 이어질 때마다 기상청에 다시
    연결하지 않고 15분 동안 결과를 재사용한다. 외부가 느려도 한 번만 짧게 시도하고,
    실패 시 장소 접근성 결과는 그대로 반환할 수 있도록 안내만 돌린다.
    """
    try:
        nx, ny = latlon_to_grid(float(lat), float(lon))
    except (TypeError, ValueError):
        return {"안내": "좌표 정보가 없어 날씨를 조회할 수 없습니다."}

    key = (nx, ny, str(target_date or ""))
    now = time.time()
    with _weather_lock:
        hit = _weather_cache.get(key)
        if hit and now - hit[0] < _WEATHER_CACHE_TTL:
            _weather_cache.move_to_end(key)
            return hit[1]

    base = datetime.datetime.now() - datetime.timedelta(days=1)   # 전날 2300 발표 = 안전
    params = {"serviceKey": DATA_KEY, "dataType": "JSON", "base_date": base.strftime("%Y%m%d"),
              "base_time": "2300", "nx": nx, "ny": ny, "numOfRows": 1000, "pageNo": 1}
    try:
        response = requests.get(f"{WEATHER}/getVilageFcst", params=params, timeout=_WEATHER_TIMEOUT)
        items = response.json()["response"]["body"]["items"]["item"]
    except Exception:
        return {"날짜": target_date or "", "안내": "날씨 조회 일시 실패(잠시 후 다시 확인해 주세요)"}

    target = target_date or items[0]["fcstDate"]
    day = [item for item in items if item["fcstDate"] == target]
    if not day:
        result = {"날짜": target, "안내": "단기예보 범위(약 3일 이내)를 벗어나 날씨 정보가 없습니다."}
    else:
        value = {}
        for item in day:
            category = item["category"]
            if category in ("TMN", "TMX"):
                value[category] = item["fcstValue"]
            elif category == "POP":
                value["POP"] = max(value.get("POP", 0), int(item["fcstValue"]))
            elif category in ("SKY", "PTY") and category not in value:
                value[category] = item["fcstValue"]
        sky = {"1": "맑음", "3": "구름많음", "4": "흐림"}.get(value.get("SKY"), "-")
        precipitation = {"0": "없음", "1": "비", "2": "비/눈", "3": "눈", "4": "소나기"}.get(value.get("PTY", "0"), "없음")
        caution = ""
        if value.get("PTY") in ("2", "3"):
            caution = "눈/빙판 — 휠체어·유모차 이동 각별히 주의"
        elif value.get("PTY") in ("1", "4"):
            caution = "비 — 우천 시 이동 주의"
        result = {
            "날짜": target, "하늘": sky, "강수형태": precipitation,
            "최저기온": value.get("TMN"), "최고기온": value.get("TMX"),
            "강수확률": value.get("POP"), "주의": caution,
        }

    with _weather_lock:
        _weather_cache[key] = (now, result)
        _weather_cache.move_to_end(key)
        while len(_weather_cache) > _WEATHER_CACHE_MAX:
            _weather_cache.popitem(last=False)
    return result


if __name__ == "__main__":
    import sys; sys.stdout.reconfigure(encoding="utf-8")
    print("=== 강원 무장애 관광지 3건 ===")
    places, total = search_places("강원", "관광지", rows=3)
    print(f"총 {total}건")
    for p in places: print(" -", p["title"], "|", p["addr"])
    print("\n=== 첫 장소 접근성 상세 ===")
    if places:
        d = accessibility_detail(places[0]["id"])
        for k, v in d.items(): print(" ", k, "=", str(v)[:50])
    print("\n=== 카카오맵 검색(강릉 카페) ===")
    for k in kakao_search("강릉 카페", 3): print(" -", k["name"], "|", k["addr"])
