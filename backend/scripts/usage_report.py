"""웹 이용 단계 합계를 본다.

사용: python backend/scripts/usage_report.py [일수, 기본 30]
비율은 같은 사람을 따라간 값이 아니라 단계별 횟수를 방문 수로 나눈 값이다.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.usage import EVENTS, KST, usage_totals  # noqa: E402

LABELS = {"visit": "방문", "result": "결과 보기", "fit": "내 조건 입력", "save": "여행 저장",
          "share": "공유", "report": "제보", "field_check": "직접 잰 정보"}
SOURCES = {"direct": "바로 방문", "place": "장소 페이지", "region": "지역 페이지", "share": "공유 링크"}


def main() -> None:
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    totals = usage_totals(datetime.now(KST).date() - timedelta(days=days - 1))
    if not totals:
        print(f"최근 {days}일 동안 기록이 없습니다.")
        return
    for source, counts in totals.items():
        visits = counts.get("visit", 0)
        print(f"[{SOURCES.get(source, source)}]")
        for event in EVENTS:
            n = counts.get(event, 0)
            print(f"  {LABELS[event]}: {n}" + (f" ({n / visits:.1%})" if visits and event != "visit" else ""))


if __name__ == "__main__":
    main()
