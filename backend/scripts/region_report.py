"""지역 검증 보고서를 HTML 파일로 만든다. 브라우저에서 열어 PDF로 인쇄할 수 있다.

  python scripts/region_report.py 부산광역시 영도구 --out ./report.html

시설별 부족한 점이 담기므로 의뢰한 기관에만 준다. 서버와 같은 SUPABASE_* 환경변수가 필요하다.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "legacy")]

from app import place_pages, region_report  # noqa: E402
from app.field_store import approved_checks  # noqa: E402


def load(sido: str, sigungu: str) -> tuple[list[dict], list[dict]]:
    from server import _access_items

    ids = [row["content_id"] for row in place_pages.place_index() if row["region"] == (sido, sigungu)]
    rows = place_pages._rows("select content_id, title, address, accessibility from accessibility_places "
                             "where content_id = any(%s)", (ids,)) if ids else []
    places = [{"콘텐츠ID": row["content_id"], "이름": row["title"], "주소": row["address"] or "",
               "시설상태": _access_items(row["accessibility"])} for row in rows]
    return places, approved_checks(places, limit=10_000)


def main() -> int:
    parser = argparse.ArgumentParser(description="지역 검증 보고서")
    parser.add_argument("sido")
    parser.add_argument("sigungu")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    places, checks = load(args.sido, args.sigungu)
    if not places:
        print("이 지역의 장소가 없어요. '부산광역시 영도구'처럼 정식 이름으로 적어 주세요.")
        return 1
    today = date.today()
    data = region_report.build(places, checks, today)
    args.out.write_text(region_report.render(f"{args.sido} {args.sigungu}", data, today), encoding="utf-8")
    print(f"{args.out}에 저장했어요. 대상 {data['대상']}곳, 잰 곳 {data['측정']}곳, 확인 완료 {data['완료']}곳")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
