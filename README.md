# 클리어루트 · 앱인토스 독립 패키지

> **갈 수 있는 여행만, 클리어루트.** 공공데이터에 근거한 무장애 여행 코스 미니앱입니다.

이 폴더는 특정 AI 도구나 호스팅에 종속되지 않습니다. 공식 앱인토스 WebView SDK는 플랫폼 어댑터로만 사용하고, 화면·도메인 모델·REST API는 표준 React/TypeScript와 FastAPI로 구성했습니다.

## 구조

| 경로 | 역할 |
|---|---|
| `src/` | 앱인토스와 일반 웹뷰에서 재사용 가능한 React UI·API 클라이언트 |
| `backend/app/` | 독립 REST API 경계와 CORS·상태 점검 |
| `backend/legacy/` | 기존 공공데이터 기반 클리어루트 추천 엔진의 복사본 |
| `apps-in-toss.config.ts` | 앱인토스 전용 설정. 이 파일을 제외한 코드에는 플랫폼 결합을 최소화 |
| `docs/` | 출시 체크리스트, 수익화 결정, 다른 AI 인수 안내 |

## 빠른 시작

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

`VITE_API_BASE_URL`을 비워두면 앱은 안전한 로컬 미리보기로 동작합니다. 실제 공공데이터를 사용하려면 `backend/.env.example`을 `backend/.env`로 복사하여 서버 키를 설정하고, 프런트엔드의 `VITE_API_BASE_URL=http://localhost:8080`을 설정하세요.

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\Activate.ps1 / macOS·Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8080
```

## 앱인토스 빌드

1. 앱인토스 콘솔에서 비게임 앱을 등록하고 **변경 불가한 `appName`**을 확정합니다.
2. `apps-in-toss.config.ts`의 `appName`, `displayName`, `icon`을 콘솔 값과 같게 설정합니다.
3. `npm run build`로 `.ait` 번들을 생성합니다.
4. 샌드박스와 토스앱에서 테스트 후 콘솔의 출시 관리에서 검수를 요청합니다.

## 보안 원칙

- `DATA_KEY`, `KAKAO_KEY`, `SUPABASE_PW`와 같은 비밀 값은 오직 `backend/.env` 또는 배포 환경변수에 둡니다.
- `.env`는 Git에 커밋하지 않습니다.
- 이 앱은 사용자에게 "100% 보장"을 약속하지 않고, 확인 근거·출처·갱신 상태와 방문 전 재확인 안내를 제공합니다.

공식 문서와 운영 순서는 `docs/RELEASE_CHECKLIST.md`에서 확인하세요.