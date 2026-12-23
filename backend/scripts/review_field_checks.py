"""현장 검증 기록을 검수한다. 서버와 같은 SUPABASE_* 환경변수가 필요하다.

  python scripts/review_field_checks.py list
  python scripts/review_field_checks.py photos CF-261223-AB12CD --out ./check
  python scripts/review_field_checks.py approve CF-261223-AB12CD [--surveyor]
  python scripts/review_field_checks.py rewards            (아직 주지 않은 리워드)
  python scripts/review_field_checks.py paid CF-261223-AB12CD
  python scripts/review_field_checks.py reject CF-261223-AB12CD --note "사진이 다른 장소예요"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import field_store  # noqa: E402
from app.measurements import ITEMS  # noqa: E402


def show(row: dict) -> None:
    print(f"\n{row['receipt_no']}  {row['place_name']} ({row['address']})")
    print(f"  확인일 {row['checked_on']} · {row['contributor']} · 사진 {row['photo_count']}장")
    for key, value in row["measurements"].items():
        item = ITEMS.get(key, {"label": key, "type": "", "unit": ""})
        text = ("있음" if value else "없음") if item["type"] == "yesno" else f"{value:g}{item['unit']}"
        print(f"  - {item['label']}: {text}")
    reason = field_store.reward_check(row["receipt_no"])
    print(f"  리워드: {reason or '승인하면 대상이에요'}")
    if row["note"]:
        print(f"  메모: {row['note']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="현장 검증 기록 검수")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("rewards")
    for name in ("photos", "approve", "reject", "paid"):
        cmd = sub.add_parser(name)
        cmd.add_argument("receipt")
        if name == "photos":
            cmd.add_argument("--out", type=Path, required=True)
        elif name != "paid":
            cmd.add_argument("--note", default="", required=name == "reject")
        if name == "approve":
            cmd.add_argument("--surveyor", action="store_true", help="교육받은 조사원의 기록으로 표시")
    args = parser.parse_args()

    if args.command == "list":
        rows = field_store.list_pending()
        for row in rows:
            show(row)
        print(f"\n검수 대기 {len(rows)}건")
        return 0
    if args.command == "rewards":
        due = field_store.unpaid_rewards()
        for row in due:
            print(f"{row['receipt_no']}  {row['place_name']}  {row['reward_won']:,}원")
        print(f"\n아직 주지 않은 리워드 {len(due)}건, {sum(row['reward_won'] for row in due):,}원")
        return 0
    receipt = args.receipt.strip().upper()
    if args.command == "photos":
        args.out.mkdir(parents=True, exist_ok=True)
        photos = field_store.load_photos(receipt)
        for index, (mime, body) in enumerate(photos, 1):
            (args.out / f"{receipt}-{index}.{mime.split('/')[-1]}").write_bytes(body)
        print(f"사진 {len(photos)}장을 {args.out}에 저장했어요.")
        return 0
    if args.command == "paid":
        done = field_store.mark_paid(receipt)
        print("지급한 것으로 적었어요." if done else "줄 리워드가 없는 접수 번호예요.")
        return 0 if done else 1
    status = "approved" if args.command == "approve" else "rejected"
    contributor = "surveyor" if getattr(args, "surveyor", False) else None
    done = field_store.review(receipt, status, args.note, contributor)
    print("처리했어요." if done else "대기 중인 접수 번호가 아니에요.")
    return 0 if done else 1


if __name__ == "__main__":
    raise SystemExit(main())
