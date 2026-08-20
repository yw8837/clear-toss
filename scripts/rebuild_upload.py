"""콘솔 업로드 폴더를 최신 스크린샷으로 정리한다.

파일명 앞의 숫자가 곧 콘솔 업로드 순서다.
소개 이미지와 만화는 기존 것을 그대로 쓰고, 앱 화면만 새로 찍은 것으로 바꾼다.
"""

import shutil
from pathlib import Path
from PIL import Image

ROOT = Path(r"C:/Users/최용우/Desktop/Toss/클리어루트")
SHOTS = ROOT / "shots_store"
DEST = ROOT / "업로드" / "2_스크린샷"
TMP = DEST.parent / "_tmp"

# 기존 파일 중 그대로 유지할 것 (현재 이름 -> 새 이름)
KEEP = {
    "7_소개_세로.png": "1_소개_세로.png",
    "9_만화_세로.png": "2_만화_세로.png",
    "8_미리보기_가로.png": "8_미리보기_가로.png",
}

# 새로 찍은 앱 화면 (원본 -> 새 이름)
NEW = {
    "01_home.png": "3_홈.png",
    "02_input.png": "4_조건선택.png",
    "03_result.png": "5_결과.png",
    "06_report.png": "6_제보.png",
    "07_datasource.png": "7_데이터출처.png",
}


def main() -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    for old, new in KEEP.items():
        src = DEST / old
        if src.exists():
            shutil.copy2(src, TMP / new)
        else:
            print("경고: 기존 파일 없음", old)

    for f in DEST.glob("*.png"):
        f.unlink()

    for new in KEEP.values():
        src = TMP / new
        if src.exists():
            shutil.copy2(src, DEST / new)

    for src_name, dst_name in NEW.items():
        src = SHOTS / src_name
        if not src.exists():
            print("없음", src_name)
            continue
        img = Image.open(src).convert("RGB")
        if img.size != (636, 1048):
            img = img.resize((636, 1048), Image.LANCZOS)
        img.save(DEST / dst_name, "PNG", optimize=True)

    shutil.rmtree(TMP, ignore_errors=True)

    print("최종 목록")
    for f in sorted(DEST.glob("*.png")):
        with Image.open(f) as im:
            print(f"  {f.name}  {im.size}")


if __name__ == "__main__":
    main()
