"""지자체에 보여줄 지역 검증 보고서.

특정 시설의 부족한 점이 담기므로 웹에 공개하지 않고, 운영자가 파일로 만들어 의뢰한 기관에만 준다.
확인하지 않은 항목은 '미확인'으로 세며, 없거나 부족하다고 쓰지 않는다.
"""
from __future__ import annotations

from datetime import date
from html import escape
from typing import Any

from .field_store import merge_checks
from .measurements import ITEMS, STANDARD

CORE = [item for item in STANDARD["items"] if item.get("core")]
# 법정 기준이 아니라 이 서비스가 '먼저 살펴볼 곳'을 고르려고 정한 값이다.
MAX_STEP_CM = 2
MIN_DOOR_CM = 90
# 공공데이터 항목과 현장 항목. 두 값이 다르면 여행자가 헛걸음할 수 있다.
PAIRS = (("restroom", "장애인 화장실", "toilet_accessible"), ("elevator", "엘리베이터", "elevator"),
         ("parking", "장애인 주차구역", "parking_accessible"))


def _value(found: dict[str, Any], key: str) -> Any:
    """비교에 쓸 수 있는 값. 1년이 지났거나 사람마다 다르면 쓰지 않는다."""
    entry = found.get(key)
    return None if not entry or entry["오래됨"] or entry["확인정도"] == "conflict" else entry["값"]


def _complete(found: dict[str, Any]) -> bool:
    """꼭 필요한 항목을 모두 두 사람이나 조사원이 확인한 곳."""
    return all(item["key"] in found and not found[item["key"]]["오래됨"]
               and found[item["key"]]["확인정도"] == "confirmed" for item in CORE)


def compare(facts: list[dict[str, Any]], found: dict[str, Any]) -> list[dict[str, Any]]:
    """공공데이터와 현장을 둘 다 아는 항목만 비교한다."""
    public = {fact["항목"]: fact for fact in facts}
    results = []
    step, bypass = _value(found, "entrance_step"), None
    if step is not None:
        bypass = bool(_value(found, "entrance_ramp") or _value(found, "alternative_entrance"))
    entrance = public.get("exit")
    if entrance and entrance["상태"] in ("available", "unavailable") and step is not None:
        usable = step <= MAX_STEP_CM or bypass
        site = f"턱 {step:g}cm" + (", 경사로나 다른 입구 있음" if bypass else "")
        results.append({"항목": "주출입구", "공공데이터": entrance["내용"], "현장": site,
                        "다름": usable != (entrance["상태"] == "available")})
    for fact_key, label, key in PAIRS:
        fact, value = public.get(fact_key), _value(found, key)
        if fact and fact["상태"] in ("available", "unavailable") and value is not None:
            results.append({"항목": label, "공공데이터": fact["내용"], "현장": "있음" if value else "없음",
                            "다름": value != (fact["상태"] == "available")})
    return results


def suggestions(found: dict[str, Any]) -> list[str]:
    tips = []
    step = _value(found, "entrance_step")
    if step is not None and step > MAX_STEP_CM and not (
            _value(found, "entrance_ramp") or _value(found, "alternative_entrance")):
        tips.append(f"입구 턱 {step:g}cm. 경사로를 놓거나 턱 없는 입구를 안내해 주세요")
    for key in ("entrance_door_width", "toilet_door_width"):
        width = _value(found, key)
        if width is not None and width < MIN_DOOR_CM:
            tips.append(f"{ITEMS[key]['label']} {width:g}cm. 폭을 미리 알리고, 고칠 때 넓히는 것을 검토해 주세요")
    if _value(found, "toilet_accessible") is False:
        tips.append("장애인 화장실 없음. 가까운 장애인 화장실의 위치를 함께 안내해 주세요")
    return tips


def build(places: list[dict[str, Any]], checks: list[dict[str, Any]], today: date) -> dict[str, Any]:
    """places: 콘텐츠ID·이름·주소·시설상태. 화면과 상관없이 숫자만 계산한다."""
    rows = []
    for source in places:
        place = {**source}
        merge_checks(place, checks, today)
        found = place.get("실측") or {}
        if not found:
            continue
        rows.append({"이름": place["이름"], "주소": place["주소"], "실측": found, "완료": _complete(found),
                     "비교": compare(place["시설상태"], found), "제안": suggestions(found),
                     "오래됨": [ITEMS[key]["label"] for key, entry in found.items() if entry["오래됨"] and key in ITEMS],
                     "어긋남": [ITEMS[key]["label"] for key, entry in found.items()
                              if entry["확인정도"] == "conflict" and key in ITEMS]})
    compared = [item for row in rows for item in row["비교"]]
    return {
        "대상": len(places), "측정": len(rows), "완료": sum(row["완료"] for row in rows),
        "항목": [(item["label"], sum(_value(row["실측"], item["key"]) is not None for row in rows)) for item in CORE],
        "비교수": len(compared), "다른수": sum(item["다름"] for item in compared),
        "장소": sorted(rows, key=lambda row: (not row["제안"], row["이름"])),
    }


def _table(head: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    top = "".join(f'<th scope="col">{escape(cell)}</th>' for cell in head)
    body = "".join("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in rows)
    return f'<div class="wide"><table><thead><tr>{top}</tr></thead><tbody>{body}</tbody></table></div>'


def _cell(row: dict[str, Any], item: dict[str, Any]) -> str:
    entry = row["실측"].get(item["key"])
    if not entry:
        return "미확인"
    value = entry["값"]
    text = ("있음" if value else "없음") if item["type"] == "yesno" else f"{value:g}{item['unit']}"
    if entry["확인정도"] == "conflict":
        return "재확인 중"
    return text + (" (1년 지남)" if entry["오래됨"] else "")


def render(region: str, data: dict[str, Any], today: date, sample: bool = False) -> str:
    rate = f"{data['다른수'] / data['비교수'] * 100:.0f}%" if data["비교수"] else "비교할 자료 없음"
    fixes = [(row["이름"], tip) for row in data["장소"] for tip in row["제안"]]
    different = [(row["이름"], item["항목"], item["공공데이터"], item["현장"])
                 for row in data["장소"] for item in row["비교"] if item["다름"]]
    again = [(row["이름"], ", ".join(row["오래됨"]) or "-", ", ".join(row["어긋남"]) or "-")
             for row in data["장소"] if row["오래됨"] or row["어긋남"]]
    none = "<p>해당하는 곳이 없습니다.</p>"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex" /><title>{escape(region)} 접근성 검증 보고서</title>
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0 auto; padding: 24px 16px 64px; max-width: 960px; color: #191f28; background: #fff; font: 16px/1.6 -apple-system, "Segoe UI", "Apple SD Gothic Neo", sans-serif; word-break: keep-all; }}
h1 {{ margin: 0 0 4px; font-size: 28px; line-height: 1.35; }} h2 {{ margin: 36px 0 10px; font-size: 20px; }}
.sample {{ padding: 12px 16px; border: 2px solid #b42318; border-radius: 10px; color: #b42318; font-weight: 700; }}
.numbers {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 16px; margin: 20px 0; }}
.numbers div {{ padding-top: 10px; border-top: 3px solid #1b64da; }}
.numbers dd {{ margin: 0; font-size: 26px; font-weight: 700; }}
.wide {{ overflow-x: auto; }} table {{ width: 100%; border-collapse: collapse; }}
th, td {{ padding: 9px 10px; border-bottom: 1px solid #d1d6db; text-align: left; vertical-align: top; min-width: 88px; }}
th {{ background: #f2f4f6; }}
@media print {{ body {{ max-width: none; padding: 0; font-size: 10pt; }} .wide {{ overflow: visible; }} th, td {{ min-width: 0; }} tr {{ break-inside: avoid; }} }}
</style></head><body>
{'<p class="sample">보고서 모양을 보여주는 예시입니다. 장소와 숫자는 모두 지어낸 것입니다.</p>' if sample else ''}
<h1>{escape(region)} 접근성 검증 보고서</h1>
<p>기준일 {today.isoformat()} · 스텝프리 트립</p>
<dl class="numbers">
<div><dt>공공데이터에 있는 곳</dt><dd>{data['대상']:,}곳</dd></div>
<div><dt>현장에서 잰 곳</dt><dd>{data['측정']:,}곳</dd></div>
<div><dt>확인이 끝난 곳</dt><dd>{data['완료']:,}곳</dd></div>
<div><dt>공공데이터와 다른 항목</dt><dd>{rate}</dd></div>
</dl>
<p>공공데이터와 현장을 둘 다 아는 {data['비교수']}개 항목 중 {data['다른수']}개가 서로 달랐습니다.</p>
<h2>먼저 살펴볼 곳</h2>
{_table(("장소", "현장 상태와 제안"), fixes) if fixes else none}
<h2>공공데이터와 현장이 다른 항목</h2>
{_table(("장소", "항목", "공공데이터", "현장"), different) if different else none}
<h2>꼭 필요한 항목의 확인 정도</h2>
{_table(("항목", "확인한 곳"), [(label, f"{count} / {data['측정']}곳") for label, count in data['항목']])}
<h2>다시 확인할 곳</h2>
{_table(("장소", "1년이 지난 항목", "사람마다 값이 다른 항목"), again) if again else none}
<h2>장소별 측정값</h2>
{_table(("장소", *(item["label"] for item in CORE)),
        [(row["이름"], *(_cell(row, item) for item in CORE)) for row in data["장소"]])}
<h2>이 보고서를 읽는 법</h2>
<ul>
<li>확인이 끝난 곳은 필수 {len(CORE)}가지를 조사원이 쟀거나 서로 다른 두 사람의 값이 맞은 곳입니다. 시설이 보낸 값은 사람 수에 넣지 않았습니다.</li>
<li>미확인은 시설이 없다는 뜻이 아니라 아직 재지 않았다는 뜻입니다.</li>
<li>먼저 살펴볼 곳은 턱 {MAX_STEP_CM}cm 초과, 문 폭 {MIN_DOOR_CM}cm 미만으로 골랐습니다. 이 서비스가 정한 값이며 법정 기준을 지켰는지 판단한 결과가 아닙니다.</li>
<li>공공데이터 출처는 한국관광공사 무장애 여행정보입니다.</li>
</ul>
</body></html>
"""
