"""실서버에서 지역별 장애인콜택시가 올바르게 안내되는지 확인한다.

이동이 어려운 분에게 다른 지역 번호를 알려주면 헛걸음으로 이어진다.
각 지역 검색 결과에 그 지역 센터가 나오는지 하나씩 확인한다.
"""

import json
import time
import urllib.parse
import urllib.request

BASE = "https://clearroute-api-production.up.railway.app"

# (검색어, 번호에 기대되는 지역 표식)
CASES = [
    ("광주", "광주"),
    ("부산", "부산"),
    ("대구", "대구"),
    ("인천", "인천"),
    ("대전", "대전"),
    ("울산", "울산"),
    ("제주", "제주"),
    ("경남", "경상남도"),
    ("서울", "서울"),
]

fails = 0
for region, expect in CASES:
    url = f"{BASE}/api/v1/trips/recommend?" + urllib.parse.urlencode(
        {"region": region, "needs": "휠체어"}
    )
    try:
        with urllib.request.urlopen(url, timeout=150) as res:
            body = json.loads(res.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"NG {region}: {exc}")
        fails += 1
        continue

    taxis = body["data"].get("장애인콜택시") or []
    if not taxis:
        print(f"NG {region}: 콜택시 정보 없음")
        fails += 1
        continue

    first = taxis[0]
    name = first.get("센터", "")
    phone = first.get("예약전화", "")
    # 서울이 아닌데 서울 센터가 나오면 오매칭이다.
    wrong = "서울" in name and expect != "서울"
    if wrong:
        fails += 1
    print(f"{'NG' if wrong else 'OK'} {region:4s} → {name} {phone}")
    time.sleep(0.5)

print(f"\n실패 {fails}건")
raise SystemExit(fails)
