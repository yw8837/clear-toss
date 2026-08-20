"""출시 후 예상되는 동시 접속 상황을 재현해 안정성을 본다.

실제 사용자는 인기 지역에 몰리고, 검색 시점도 조금씩 어긋난다.
그 특성을 반영해 요청을 약간의 간격을 두고 겹치게 보낸다.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://clearroute-api-production.up.railway.app"


def call(args):
    region, needs, delay = args
    time.sleep(delay)
    url = f"{BASE}/api/v1/trips/recommend?" + urllib.parse.urlencode(
        {"region": region, "needs": needs}
    )
    started = time.time()
    try:
        with urllib.request.urlopen(url, timeout=150) as res:
            body = json.loads(res.read().decode("utf-8"))
        n = len(body["data"].get("추천_관광지") or [])
        return True, region, n, body["meta"].get("cached"), round(time.time() - started, 1)
    except urllib.error.HTTPError as exc:
        return False, region, f"HTTP {exc.code}", None, round(time.time() - started, 1)
    except Exception as exc:  # noqa: BLE001
        return False, region, str(exc)[:40], None, round(time.time() - started, 1)


# 인기 지역에 몰리는 현실적인 분포. 0.4초 간격으로 진입한다.
jobs = []
plan = ["서울", "서울", "부산", "서울", "제주", "부산", "경복궁", "서울", "제주", "대구"]
for i, region in enumerate(plan):
    jobs.append((region, "휠체어", i * 0.4))

print(f"=== 동시 접속 {len(jobs)}건 (0.4초 간격 진입) ===")
started = time.time()
with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
    rows = list(ex.map(call, jobs))

fails = 0
for ok, region, n, cached, took in rows:
    if not ok:
        fails += 1
    print(f"{'OK' if ok else 'NG'} {region:6s} {n} cached={cached} ({took}s)")

total = round(time.time() - started, 1)
times = [t for *_, t in rows]
print(f"\n전체 {total}s, 실패 {fails}건, 최대 응답 {max(times)}s, 평균 {round(sum(times)/len(times),1)}s")
raise SystemExit(fails)
