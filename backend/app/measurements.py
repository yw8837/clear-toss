"""현장 측정 표준. 무엇을 어떤 단위로 재는지 한 곳에서 정한다.

화면과 서버가 같은 `measurement_standard.json`을 읽는다. 항목을 바꾸면 version을 올려,
예전 기준으로 잰 값과 섞이지 않게 한다.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path
from typing import Any

STANDARD: dict[str, Any] = json.loads(
    (Path(__file__).with_name("measurement_standard.json")).read_text(encoding="utf-8")
)
ITEMS = {item["key"]: item for item in STANDARD["items"]}
MAX_AGE_DAYS = 365
# 오래된 측정값은 버리지 않되 다시 확인이 필요하다고 알린다.
STALE_AFTER_DAYS = 365


class MeasurementError(ValueError):
    """측정값이 표준에 맞지 않을 때."""


def clean_measurements(raw: str) -> dict[str, float | bool]:
    """JSON 문자열을 검증한다. 모르는 항목은 아예 보내지 않는 것이 약속이다."""
    try:
        data = json.loads(raw or "")
    except json.JSONDecodeError as exc:
        raise MeasurementError("측정값 형식이 올바르지 않아요.") from exc
    if not isinstance(data, dict) or not data:
        raise MeasurementError("직접 확인한 항목을 하나 이상 적어 주세요.")

    out: dict[str, float | bool] = {}
    for key, value in data.items():
        item = ITEMS.get(key)
        if item is None:
            raise MeasurementError("지원하지 않는 측정 항목이 있어요.")
        if item["type"] == "yesno":
            if not isinstance(value, bool):
                raise MeasurementError(f"{item['label']}은(는) 있음과 없음 중에 골라 주세요.")
            out[key] = value
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise MeasurementError(f"{item['label']}은(는) 숫자로 적어 주세요.")
        if not item["min"] <= value <= item["max"]:
            raise MeasurementError(
                f"{item['label']}은(는) {item['min']}~{item['max']}{item['unit']} 사이로 적어 주세요."
            )
        out[key] = round(float(value), 1)
    return out


def clean_checked_on(raw: str, today: date | None = None) -> str:
    today = today or date.today()
    try:
        value = date.fromisoformat((raw or "").strip())
    except ValueError as exc:
        raise MeasurementError("확인한 날짜를 골라 주세요.") from exc
    # 서버는 UTC로 돌기 때문에 한국의 오늘이 하루 앞설 수 있다.
    if value > today + timedelta(days=1):
        raise MeasurementError("확인한 날짜는 오늘까지만 고를 수 있어요.")
    if value < today - timedelta(days=MAX_AGE_DAYS):
        raise MeasurementError("1년이 지난 정보예요. 다시 확인한 뒤 보내 주세요.")
    return value.isoformat()
