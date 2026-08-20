"""무장애 정보 제보 접수·조회.

공공데이터에 없는 장소를 사용자가 사진과 함께 제보하면 접수 번호를 발급한다.
검수를 통과한 제보만 서비스에 반영하며, 승인 전에는 외부에 노출하지 않는다.
개인 식별 정보(로그인·연락처)는 수집하지 않는다.
"""
from __future__ import annotations

import hashlib
import os
import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any

MAX_PHOTOS = 3
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_TOTAL_BYTES = 12 * 1024 * 1024
ALLOWED_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
ALLOWED_NEEDS = ("휠체어", "영유아", "임산부", "고령")
ALLOWED_FACILITIES = (
    "경사로",
    "엘리베이터",
    "장애인 화장실",
    "장애인 주차",
    "수유실",
    "기저귀교환대",
    "점자블록",
    "휠체어 대여",
)

# 이미지 시그니처 검증용 매직 바이트. 확장자·헤더 위조를 걸러낸다.
_MAGIC = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
)


class ReportError(ValueError):
    """사용자 입력 문제로 접수를 거절할 때 사용한다."""


def _sniff_mime(blob: bytes) -> str | None:
    for prefix, mime in _MAGIC:
        if blob.startswith(prefix):
            return mime
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        return "image/webp"
    return None


# 제어문자와 태그 형태의 입력을 제거해 검수 화면·로그에서의 오작동을 막는다.
_TAGLIKE = re.compile(r"<[^>]*>")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean_text(value: str, limit: int, field: str, required: bool = False) -> str:
    text = _CONTROL.sub("", value or "")
    text = _TAGLIKE.sub(" ", text)
    text = text.replace("<", "").replace(">", "")
    text = re.sub(r"\s+", " ", text).strip()
    if required and not text:
        raise ReportError(f"{field}을(를) 입력해 주세요.")
    if len(text) > limit:
        raise ReportError(f"{field}은(는) {limit}자 이내로 입력해 주세요.")
    return text


def _clean_list(raw: str, allowed: tuple[str, ...], field: str, required: bool) -> list[str]:
    items = [item.strip() for item in (raw or "").split(",") if item.strip()]
    unknown = [item for item in items if item not in allowed]
    if unknown:
        raise ReportError(f"지원하지 않는 {field} 항목이 있어요.")
    if required and not items:
        raise ReportError(f"{field}을(를) 하나 이상 선택해 주세요.")
    # 순서를 유지하면서 중복 제거
    return list(dict.fromkeys(items))


def make_receipt_no() -> str:
    """사람이 읽고 말하기 쉬운 접수 번호."""
    stamp = datetime.now(timezone.utc).strftime("%y%m%d")
    return f"CR-{stamp}-{secrets.token_hex(3).upper()}"


def validate_photos(files: list[tuple[str, bytes]]) -> list[dict[str, Any]]:
    """업로드된 사진을 검증하고 저장용 메타데이터를 만든다."""
    if len(files) > MAX_PHOTOS:
        raise ReportError(f"사진은 최대 {MAX_PHOTOS}장까지 올릴 수 있어요.")

    total = 0
    checked: list[dict[str, Any]] = []
    for filename, blob in files:
        if not blob:
            continue
        if len(blob) > MAX_PHOTO_BYTES:
            raise ReportError("사진 한 장은 5MB 이하여야 해요.")
        total += len(blob)
        if total > MAX_TOTAL_BYTES:
            raise ReportError("사진 전체 용량이 너무 커요. 장수를 줄여 주세요.")

        mime = _sniff_mime(blob)
        if mime not in ALLOWED_MIME:
            raise ReportError("jpg, png, webp 형식의 사진만 올릴 수 있어요.")

        checked.append(
            {
                "object_name": f"{uuid.uuid4().hex}{ALLOWED_MIME[mime]}",
                "mime": mime,
                "bytes": len(blob),
                "sha256": hashlib.sha256(blob).hexdigest(),
                "original_name": os.path.basename(filename or "")[:120],
                "blob": blob,
            }
        )
    return checked


def build_report(
    *,
    place_name: str,
    address: str,
    needs: str,
    facilities: str,
    note: str,
    photos: list[tuple[str, bytes]],
) -> dict[str, Any]:
    """제보 입력을 검증해 저장 가능한 레코드로 변환한다."""
    record = {
        "id": str(uuid.uuid4()),
        "receipt_no": make_receipt_no(),
        "status": "pending",
        "place_name": _clean_text(place_name, 80, "장소 이름", required=True),
        "address": _clean_text(address, 160, "주소 또는 지역", required=True),
        "needs": _clean_list(needs, ALLOWED_NEEDS, "이용 조건", required=True),
        "facilities": _clean_list(facilities, ALLOWED_FACILITIES, "확인한 시설", required=True),
        "note": _clean_text(note, 300, "추가 설명"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    record["photos"] = validate_photos(photos)
    return record
