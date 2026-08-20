"""시도 정규화가 의도대로 동작하는지 배포 전에 확인한다."""

import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("srv", Path("out_server.py"))
assert spec and spec.loader

# 모듈 전체를 불러오면 외부 의존이 필요하므로 함수만 떼어 실행한다.
source = Path("out_server.py").read_text(encoding="utf-8")
start = source.index("_SIDO_STANDARD = {")
end = source.index("def _haversine_m(")
snippet = source[start:end]

ns: dict = {}
exec(snippet, ns)  # noqa: S102
normalize = ns["_normalize_sido"]

CASES = [
    # (입력 표기, 전체 주소, 기대 결과)
    ("전남광주통합특별시", "전남광주통합특별시 북구 첨단연신로", "광주광역시"),
    ("광주광역시", "광주광역시 동구", "광주광역시"),
    ("서울특별시", "서울특별시 종로구", "서울특별시"),
    ("부산광역시", "부산광역시 해운대구", "부산광역시"),
    ("강원도", "강원도 춘천시", "강원특별자치도"),
    ("강원특별자치도", "강원특별자치도 춘천시", "강원특별자치도"),
    ("전라북도", "전라북도 전주시", "전북특별자치도"),
    ("제주도", "제주도 서귀포시", "제주특별자치도"),
    ("제주특별자치도", "제주특별자치도 제주시", "제주특별자치도"),
    ("경기도", "경기도 수원시", "경기도"),
    ("충청남도", "충청남도 천안시", "충청남도"),
    ("세종특별자치시", "세종특별자치시", "세종특별자치시"),
    ("", "", ""),
]

fails = 0
for raw, full, expect in CASES:
    got = normalize(raw, full)
    ok = got == expect
    if not ok:
        fails += 1
    print(f"{'OK' if ok else 'NG'} {raw or '(빈값)':16s} → {got or '(빈값)'} (기대 {expect or '(빈값)'})")

print(f"\n실패 {fails}건")
raise SystemExit(fails)
