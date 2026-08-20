"""배포 전에 캐시 로직만 떼어내 검증한다.

실제 외부 API 없이 캐시 보관·만료·용량 제한이 의도대로 동작하는지 확인한다.
"""

import time
from collections import OrderedDict
from typing import Any

RECOMMEND_CACHE_TTL_SECONDS = 2
RECOMMEND_CACHE_MAX_ENTRIES = 3

_recommend_cache: "OrderedDict[tuple, tuple[float, dict]]" = OrderedDict()


def _cache_lookup(key):
    entry = _recommend_cache.get(key)
    if entry is None:
        return None
    saved_at, value = entry
    if time.monotonic() - saved_at > RECOMMEND_CACHE_TTL_SECONDS:
        _recommend_cache.pop(key, None)
        return None
    _recommend_cache.move_to_end(key)
    return value


def _cache_store(key, value):
    _recommend_cache[key] = (time.monotonic(), value)
    _recommend_cache.move_to_end(key)
    while len(_recommend_cache) > RECOMMEND_CACHE_MAX_ENTRIES:
        _recommend_cache.popitem(last=False)


def main() -> int:
    fails = 0

    def check(cond, name):
        nonlocal fails
        if not cond:
            fails += 1
        print(f"{'OK' if cond else 'NG'} {name}")

    k1 = ("서울", "휠체어", "", "")
    check(_cache_lookup(k1) is None, "빈 캐시는 None")

    _cache_store(k1, {"n": 1})
    check(_cache_lookup(k1) == {"n": 1}, "저장 후 조회")

    # 용량 제한
    for i in range(5):
        _cache_store((f"지역{i}", "휠체어", "", ""), {"n": i})
    check(
        len(_recommend_cache) <= RECOMMEND_CACHE_MAX_ENTRIES,
        f"용량 제한 유지 ({len(_recommend_cache)}개)",
    )

    # 만료
    k2 = ("부산", "영유아", "", "")
    _cache_store(k2, {"n": 9})
    check(_cache_lookup(k2) == {"n": 9}, "만료 전 조회")
    time.sleep(RECOMMEND_CACHE_TTL_SECONDS + 0.3)
    check(_cache_lookup(k2) is None, "만료 후 None")

    # 서로 다른 조건은 구분돼야 한다
    a = ("서울", "휠체어", "", "")
    b = ("서울", "영유아", "", "")
    _cache_store(a, {"who": "휠체어"})
    _cache_store(b, {"who": "영유아"})
    check(_cache_lookup(a) != _cache_lookup(b), "조건별 분리 보관")

    print(f"\n실패 {fails}건")
    return fails


if __name__ == "__main__":
    raise SystemExit(main())
