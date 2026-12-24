"""웹 이용 단계를 하루 합계로만 센다.

누가 했는지는 저장하지 않는다. 기기 번호, IP, 검색어, 휠체어 치수도 받지 않는다.
테이블은 sql/004_usage_daily.sql로 만든다.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .report_store import _db_conn

KST = timezone(timedelta(hours=9))
# 순서가 곧 퍼널 순서다. 화면(src/lib/usage.ts)과 같은 이름을 쓴다.
EVENTS = ("visit", "result", "fit", "save", "share", "report", "field_check")

Event = Literal["visit", "result", "fit", "save", "share", "report", "field_check"]
Source = Literal["direct", "place", "region", "share"]


class UsageBody(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    event: Event
    source: Source = Field(default="direct", alias="from")


def add_usage(event: str, source: str) -> None:
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "insert into usage_daily (day, event, source, total) values (%s, %s, %s, 1) "
                "on conflict (day, event, source) do update set total = usage_daily.total + 1",
                (datetime.now(KST).date(), event, source),
            )
    finally:
        conn.close()


def usage_totals(since: date) -> dict[str, dict[str, int]]:
    """들어온 길별 단계 합계. {'place': {'visit': 10, 'fit': 2}} 모양이다."""
    conn = _db_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "select source, event, sum(total) from usage_daily where day >= %s group by source, event",
                (since,),
            )
            out: dict[str, dict[str, int]] = {}
            for source, event, total in cur.fetchall():
                out.setdefault(source, {})[event] = int(total)
            return out
    finally:
        conn.close()
