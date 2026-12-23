# -*- coding: utf-8 -*-
"""공공데이터의 접근성 문장을 '된다 / 일부만 된다 / 안 된다 / 모른다'로 읽는다.

예전에는 항목에 글자가 있기만 하면 확인된 시설로 셌다. 그래서 '휠체어 출입 어려움'도
안심포인트로 표시됐다. 이제는 문장의 뜻을 읽고, 뜻이 분명하지 않으면 모른다고 둔다.
"""
from __future__ import annotations

import re

AVAILABLE = "available"      # 이용할 수 있다고 적혀 있음
LIMITED = "limited"          # 되는 부분과 안 되는 부분이 함께 적혀 있음
UNAVAILABLE = "unavailable"  # 없거나 이용하기 어렵다고 적혀 있음
UNKNOWN = "unknown"          # 적혀 있지 않거나 뜻이 분명하지 않음

_NO_INFO = re.compile(r"정보\s*없|확인\s*(필요|불가|안)|미확인|알\s*수\s*없|문의\s*(필요|바람|요망)|해당\s*(사항\s*)?없")

# '턱이 없어'처럼 없다는 말이 좋은 뜻인 표현. 먼저 바꿔 두어야 부정으로 읽지 않는다.
_BARRIER = r"(?:문?턱|단차|계단|장애물|높이\s*차이?|높낮이\s*차이?|경사(?!로))"
_GOOD_ABSENCE = re.compile(
    _BARRIER + r"\s*(?:이|가|은|는|도)?\s*(?:거의|전혀)?\s*없\S*"
    r"|(?:어려움|불편함?|제한|무리|지장|문제)\s*(?:이|은|도)?\s*없\S*"
    r"|(?:가파르|높|급하|어렵|불편하|심하)지\s*않\S*"
    r"|(?:낮|완만)\S*"
)
_IRRELEVANT_ABSENCE = re.compile(r"(?:예약|요금|비용|별도|추가|보증금|신분증)\S*\s*(?:절차\s*)?(?:필요\s*)?없\S*")
_BARRIER_PRESENT = re.compile(
    _BARRIER + r"\s*(?:이|가|은|는|도|으로|로)?\s*(?:조금|약간|다소|매우|\d+\s*(?:cm|센티\S*|개|칸))?\s*(?:있|높|많|이동|만\s)\S*"
    r"|가파\S*|경사가?\s*(?:급|심)\S*|급경사\S*"
)
_NEGATIVE = re.compile(
    r"미설치|미비치|미운영|미구비"
    r"|(?:(?:설치|비치|구비|운영|제공|마련|이용|접근|출입|진입|동반|사용|입장|대여|통행|이동|주차)\S*\s*)?"
    r"(?:(?:되어|돼|하고)\s*있지\s*않\S*|\S*지\s*않\S*|불가능?\S*|어려\S*|어렵\S*|힘들\S*|힘듦|곤란\S*|불편\S*|제한\S*|금지\S*|없\S*|안\s?(?:됨|됩|되|돼)\S*|못\s?(?:함|하|합)\S*|폐쇄\S*|고장\S*|중단\S*)"
)
_POSITIVE = re.compile(r"가능|있|설치|구비|비치|완비|운영|제공|대여|마련|보유|갖추|무장애|허용|쉬움|쉽|용이|편리|상주")
_COUNT = re.compile(r"(?<!\d)[1-9]\d*\s*(?:대|개|면|곳|개소|실|석|층)")
_RAMP_OR_ENTRY = re.compile(r"경사로|(?:접근|출입|진입|이용|통행|이동)\s*(?:이|은)?\s*가능")


def clean_text(value) -> str:
    """'대여 가능_무장애 편의시설'처럼 뒤에 붙은 분류 꼬리표와 태그를 뗀다."""
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    return re.sub(r"\s+", " ", text.split("_")[0]).strip()


def _counted_apart(value) -> bool:
    """'주차구역 2대 / 보행로가 없음'처럼 개수와 부정이 서로 다른 문장에 적혔는지 본다."""
    lines = re.split(r"<br\s*/?>|[\n.]", str(value or ""))
    return any(_COUNT.search(line) and not _NEGATIVE.search(line) for line in lines)


def classify(value, key: str = "") -> str:
    text = clean_text(value)
    if not text or _NO_INFO.search(text):
        return UNKNOWN
    # 1층뿐인 건물은 엘리베이터가 없어도 불편이 아니다. 다만 있다고도 하지 않는다.
    if key == "elevator" and re.search(r"단층|1층\s*건물", text):
        return UNKNOWN

    rest, good = _GOOD_ABSENCE.subn(" ", text)
    rest = _IRRELEVANT_ABSENCE.sub(" ", rest)
    rest, barriers = _BARRIER_PRESENT.subn(" ", rest)
    rest, negatives = _NEGATIVE.subn(" ", rest)
    positive = bool(good or _POSITIVE.search(rest))

    if negatives:
        return LIMITED if positive or _counted_apart(value) else UNAVAILABLE
    if barriers:
        # '단차가 있으나 경사로가 있어 접근 가능'은 갈 수 있다는 뜻이다.
        if _RAMP_OR_ENTRY.search(rest):
            return AVAILABLE
        return LIMITED if positive else UNAVAILABLE
    if positive or _COUNT.search(rest):
        return AVAILABLE
    return UNKNOWN
