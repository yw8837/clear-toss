"""출시 직전 실서버 전수 점검 (개선판).

앞선 판본은 동시 호출로 서버에 부하를 주어 스스로 실패를 만들었고,
CORS 검사에서 한글 URL 인코딩을 빠뜨렸으며, 공공데이터에 없는 장소를
실패로 세는 오류가 있었다. 이번에는 순차 호출을 기본으로 하고
기대값을 실제 서비스 규칙에 맞춘다.
"""

import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = "https://clearroute-api-production.up.railway.app"
ALLOWED_ORIGIN = "https://clearroute.web.tossmini.com"

results: list[tuple[bool, str, str]] = []


def log(ok: bool, name: str, detail: str = "") -> None:
    results.append((ok, name, detail))
    print(f"{'OK' if ok else 'NG'} | {name} | {detail}")


def recommend(region: str, needs: str = "휠체어", timeout: int = 130):
    url = f"{BASE}/api/v1/trips/recommend?" + urllib.parse.urlencode(
        {"region": region, "needs": needs}
    )
    started = time.time()
    with urllib.request.urlopen(url, timeout=timeout) as res:
        body = json.loads(res.read().decode("utf-8"))
    return body, round(time.time() - started, 1)


def check_health() -> None:
    try:
        with urllib.request.urlopen(f"{BASE}/healthz", timeout=30) as res:
            body = json.loads(res.read().decode("utf-8"))
        log(body.get("status") == "ok", "헬스체크", body.get("service", ""))
    except Exception as exc:  # noqa: BLE001
        log(False, "헬스체크", str(exc))


def check_cors() -> None:
    query = urllib.parse.urlencode({"region": "서울", "needs": "휠체어"})
    target = f"{BASE}/api/v1/trips/recommend?{query}"

    req = urllib.request.Request(
        target,
        method="OPTIONS",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "GET",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            allow = res.headers.get("access-control-allow-origin")
        log(allow == ALLOWED_ORIGIN, "CORS 허용 도메인 통과", str(allow))
    except Exception as exc:  # noqa: BLE001
        log(False, "CORS 허용 도메인 통과", str(exc))

    req2 = urllib.request.Request(
        target,
        method="OPTIONS",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    try:
        with urllib.request.urlopen(req2, timeout=30) as res:
            allow = res.headers.get("access-control-allow-origin")
        log(allow is None, "CORS 외부 도메인 차단", f"allow={allow}")
    except urllib.error.HTTPError as exc:
        log(exc.code in (400, 403), "CORS 외부 도메인 차단", f"HTTP {exc.code}")
    except Exception as exc:  # noqa: BLE001
        log(False, "CORS 외부 도메인 차단", str(exc))


def check_security_headers() -> None:
    try:
        with urllib.request.urlopen(f"{BASE}/healthz", timeout=30) as res:
            h = res.headers
        checks = {
            "x-content-type-options": "nosniff",
            "x-frame-options": "DENY",
            "referrer-policy": "no-referrer",
        }
        missing = [k for k, v in checks.items() if h.get(k) != v]
        log(not missing, "보안 헤더", "누락 " + ", ".join(missing) if missing else "정상")
    except Exception as exc:  # noqa: BLE001
        log(False, "보안 헤더", str(exc))


# 관광공사 무장애 데이터에 등재된 장소 (verified 기대)
VERIFIED_DESTS = ["국립중앙박물관", "경복궁", "해운대해수욕장", "성산일출봉", "에버랜드"]
# 데이터에 없는 일반 상업시설 (not_verified 기대 = 정직한 표시)
UNVERIFIED_DESTS = ["스타벅스 광화문점", "전주한옥마을"]

REGIONS = [
    "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
    "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주",
]


def check_destinations() -> None:
    for name in VERIFIED_DESTS:
        try:
            body, took = recommend(name)
            places = body["data"].get("추천_관광지") or [{}]
            first = places[0]
            ok = first.get("목적지상태") == "verified"
            log(ok, f"목적지 {name}", f"1위={first.get('이름')} {took}s")
        except Exception as exc:  # noqa: BLE001
            log(False, f"목적지 {name}", str(exc)[:60])

    for name in UNVERIFIED_DESTS:
        try:
            body, took = recommend(name)
            places = body["data"].get("추천_관광지") or [{}]
            first = places[0]
            # 데이터가 없으면 not_verified로 정직하게 알려야 한다.
            ok = first.get("목적지상태") in ("not_verified", "needs_check")
            log(ok, f"미등재 {name}", f"상태={first.get('목적지상태')} {took}s")
        except Exception as exc:  # noqa: BLE001
            log(False, f"미등재 {name}", str(exc)[:60])


def check_regions() -> None:
    for region in REGIONS:
        try:
            body, took = recommend(region, "영유아")
            data = body["data"]
            n = len(data.get("추천_관광지") or [])
            support = bool(data.get("장애인콜택시"))
            ok = n > 0 or support
            log(ok, f"지역 {region}", f"{n}곳 이동지원={support} {took}s")
        except Exception as exc:  # noqa: BLE001
            log(False, f"지역 {region}", str(exc)[:60])


def check_validation() -> None:
    cases = [
        ({"region": "", "needs": "휠체어"}, "빈 지역"),
        ({"region": "서울", "needs": "외계인"}, "허용 안 된 조건"),
        ({"region": "가" * 200, "needs": "휠체어"}, "과도한 길이"),
    ]
    for params, name in cases:
        url = f"{BASE}/api/v1/trips/recommend?" + urllib.parse.urlencode(params)
        try:
            with urllib.request.urlopen(url, timeout=40):
                log(False, f"입력 검증 - {name}", "차단되지 않음")
        except urllib.error.HTTPError as exc:
            log(exc.code == 422, f"입력 검증 - {name}", f"HTTP {exc.code}")
        except Exception as exc:  # noqa: BLE001
            log(False, f"입력 검증 - {name}", str(exc)[:50])


def check_reports() -> None:
    boundary = "----clearroute" + uuid.uuid4().hex
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00"
        b"\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    fields = {
        "placeName": "출시전점검",
        "address": "서울특별시 종로구",
        "needs": "휠체어",
        "facilities": "경사로",
    }

    def build(filename: str, content: bytes, mime: str) -> bytes:
        buf = io.BytesIO()
        for k, v in fields.items():
            buf.write(f"--{boundary}\r\n".encode())
            buf.write(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode())
            buf.write(f"{v}\r\n".encode())
        buf.write(f"--{boundary}\r\n".encode())
        buf.write(
            f'Content-Disposition: form-data; name="photos"; filename="{filename}"\r\n'.encode()
        )
        buf.write(f"Content-Type: {mime}\r\n\r\n".encode())
        buf.write(content)
        buf.write(f"\r\n--{boundary}--\r\n".encode())
        return buf.getvalue()

    def post(data: bytes):
        req = urllib.request.Request(
            f"{BASE}/api/v1/reports",
            data=data,
            method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.loads(res.read().decode("utf-8"))

    receipt = None
    try:
        body = post(build("t.png", png, "image/png"))
        stored = body.get("photosStored") or body.get("data", {}).get("photosStored")
        receipt = body.get("receiptNo") or body.get("data", {}).get("receiptNo")
        log(bool(stored), "사진 제보 저장", f"photosStored={stored} 접수={receipt}")
    except Exception as exc:  # noqa: BLE001
        log(False, "사진 제보 저장", str(exc)[:60])

    try:
        post(build("fake.png", b"<html>not an image</html>", "image/png"))
        log(False, "위조 파일 차단", "차단되지 않음")
    except urllib.error.HTTPError as exc:
        log(exc.code in (400, 422), "위조 파일 차단", f"HTTP {exc.code}")
    except Exception as exc:  # noqa: BLE001
        log(False, "위조 파일 차단", str(exc)[:60])

    if receipt:
        try:
            url = f"{BASE}/api/v1/reports/{urllib.parse.quote(receipt)}"
            with urllib.request.urlopen(url, timeout=40) as res:
                body = json.loads(res.read().decode("utf-8"))
            found = body.get("receiptNo") or body.get("data", {}).get("receiptNo")
            log(found == receipt, "제보 조회", f"접수번호 {found}")
        except Exception as exc:  # noqa: BLE001
            log(False, "제보 조회", str(exc)[:60])


def main() -> int:
    print("=== 클리어루트 출시 전 실서버 전수 점검 ===\n")
    print("[기반]")
    check_health()
    check_cors()
    check_security_headers()

    print("\n[입력 검증]")
    check_validation()

    print("\n[특정 목적지]")
    check_destinations()

    print("\n[전국 광역 17곳]")
    check_regions()

    print("\n[제보]")
    check_reports()

    failed = [r for r in results if not r[0]]
    print(f"\n총 {len(results)}건 중 실패 {len(failed)}건")
    for _, name, detail in failed:
        print(f"  - {name}: {detail}")
    return len(failed)


if __name__ == "__main__":
    raise SystemExit(main())
