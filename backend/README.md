# 클리어루트 백엔드

FastAPI가 기존 `legacy/` 추천 엔진을 REST API로 제공하고, 토스 로그인·계정별 저장·알림 설정·연결 해제 콜백을 관리합니다. `notification_worker`는 같은 코드와 데이터베이스를 사용하지만 Railway 예약 서비스에서 한 번 실행한 뒤 종료합니다.

## 로컬 실행

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8080
```

토스 mTLS·스마트 발송 환경변수가 없거나 기능 플래그가 `false`이면 로그인·알림만 비활성화되고 공개 검색·제보 API는 계속 동작합니다.

## 주요 경로

| 경로 | 역할 |
| --- | --- |
| `GET /healthz` | 헬스체크 |
| `GET /api/v1/trips/recommend` | 여행지·날씨·이동지원·주변 숙소 추천 |
| `POST /api/v1/auth/toss/exchange` | 토스 인가 코드 교환과 내부 세션 발급 |
| `GET·POST /api/v1/auth/toss/unlink` | 인증된 연결 해제·약관 철회·탈퇴 콜백 |
| `GET·POST /api/v1/saved-trips` | 사용자별 저장 여행 조회·생성 |
| `PATCH /api/v1/saved-trips/{id}/alerts` | 저장별 날씨·정보 알림 설정 |
| `GET /terms` | 토스 로그인 등록용 공개 서비스 이용약관 |
| `GET /privacy` | 공개 개인정보 처리방침 |
| `POST /api/v1/reports` | 무장애 정보 제보 |

## 알림 예약 작업

```bash
python -m app.notification_worker
```

Railway에서는 같은 Docker 이미지를 사용하고 Start Command만 위 명령으로 바꿉니다. 권장 예약은 `0 0,12 * * *`이며 UTC 기준 한국시간 09:00·21:00입니다.

## 검증

```bash
python scripts/test_auth_saved_api.py
python scripts/test_notification_worker.py
python scripts/test_nearby_stays.py
python scripts/smoke_release_api.py
```

실제 환경변수와 인증서 내용은 Git에 커밋하지 않습니다. 전체 Railway 설정은 `../docs/BACKEND_DEPLOYMENT.md`를 따릅니다.
