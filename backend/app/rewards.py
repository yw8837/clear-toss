"""리워드 규칙. 금액과 예산은 환경변수로 정하고, 기본값은 0원(운영하지 않음)이다.

좋은 결과든 나쁜 결과든 같은 금액을 준다. 결과에 따라 금액이 다르면 값을 꾸밀 이유가 생긴다.
이 파일은 줄 금액을 정하고 기록하는 데까지만 쓴다. 실제 지급은 하지 않는다.
"""
from __future__ import annotations

import os
from typing import Any

from .measurements import STANDARD

CORE_KEYS = tuple(item["key"] for item in STANDARD["items"] if item.get("core"))
# 1층만 쓰는 곳에는 엘리베이터가 없어 비워 두라고 안내한다. 비웠다고 리워드를 막지 않는다.
REWARD_KEYS = tuple(key for key in CORE_KEYS if key != "elevator")
PER_PLACE = 2  # 한 곳에 두 사람까지
PER_MONTH = 10  # 한 사람이 한 달에 받을 수 있는 건수
MIN_PHOTOS = 2


def _amount(name: str) -> int:
    try:
        return max(0, int(os.getenv(name, "0")))
    except ValueError:
        return 0


def program() -> dict[str, int]:
    return {"rewardWon": _amount("REPORT_REWARD_WON"), "perPlace": PER_PLACE,
            "perMonth": PER_MONTH, "minPhotos": MIN_PHOTOS}


def reason_not_payable(record: dict[str, Any], history: dict[str, int]) -> str:
    """리워드를 줄 수 없는 이유. 줄 수 있으면 빈 글을 돌려준다."""
    won = _amount("REPORT_REWARD_WON")
    if not won:
        return "리워드를 운영하지 않는 기간이에요."
    if record["contributor"] != "visitor":
        return "시설과 조사원이 보낸 기록은 리워드 대상이 아니에요."
    if not record.get("reporter_key"):
        return "제보한 기기를 구분할 수 없어요."
    if not record.get("content_id"):
        return "장소 번호가 없는 제보예요."
    missing = [key for key in REWARD_KEYS if key not in (record["measurements"] or {})]
    if missing:
        return f"꼭 필요한 항목 {len(missing)}개가 빠졌어요."
    if record["photo_count"] < MIN_PHOTOS:
        return f"줄자 눈금이 보이는 사진이 {MIN_PHOTOS}장 이상 필요해요."
    if history["same_photo"]:
        return "다른 제보와 같은 사진이 있어요."
    if history["mine_here"]:
        return "같은 사람이 이 장소로 이미 리워드를 받았어요."
    if history["place"] >= PER_PLACE:
        return f"이 장소는 이미 {PER_PLACE}명의 제보를 받았어요."
    if history["month"] >= PER_MONTH:
        return f"한 달에 {PER_MONTH}건까지 받을 수 있어요."
    if history["spent"] + won > _amount("REPORT_REWARD_BUDGET_WON"):
        return "정해 둔 예산을 다 썼어요."
    return ""
