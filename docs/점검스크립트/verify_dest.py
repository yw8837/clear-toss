"""목적지 검색 시 1순위 일치와 coverage 값을 검증한다."""

import json
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://clearroute-api-production.up.railway.app"
CASES = ["국립중앙박물관", "경복궁", "해운대해수욕장", "성산일출봉", "스타벅스 광화문점"]


def call(region: str):
    url = f"{BASE}/api/v1/trips/recommend?" + urllib.parse.urlencode(
        {"region": region, "needs": "휠체어"}
    )
    with urllib.request.urlopen(url, timeout=120) as res:
        return json.loads(res.read().decode("utf-8"))


def main() -> int:
    bad = 0
    for region in CASES:
        try:
            body = call(region)
        except Exception as exc:  # noqa: BLE001
            print(f"NG {region}: {exc}")
            bad += 1
            continue
        places = body["data"].get("추천_관광지") or [{}]
        first = places[0]
        cov = body["meta"].get("coverage")
        state = first.get("목적지상태")
        name = first.get("이름")
        if region == "스타벅스 광화문점":
            ok = state == "not_verified"
        else:
            ok = state == "verified" and cov == "ok"
        if not ok:
            bad += 1
        print(f"{'OK' if ok else 'NG'} {region} → 1위={name} 상태={state} coverage={cov}")
        time.sleep(1)
    print("실패", bad)
    return bad


if __name__ == "__main__":
    sys.exit(main())
