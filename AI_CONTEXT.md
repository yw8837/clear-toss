# 클리어루트 프로젝트 컨텍스트

> **AI·개발자용 시작 문서입니다.** 이 폴더를 열었다면, 코드를 바꾸기 전에 이 문서와 `README.md`, `docs/RELEASE_CHECKLIST.md`를 순서대로 읽으세요.

## 1. 제품과 목표

클리어루트는 휠체어 이용자, 영유아·유모차 동반 가족, 임산부, 고령자가 **실제로 이동 가능한 여행 장소와 동선**을 찾도록 돕는 앱인토스 비게임 미니앱입니다.

> 핵심 문구: **갈 수 있는 여행만, 클리어루트.**

서비스는 장소 수를 많이 보여주는 대신 사용자의 조건에 맞는지, **왜 갈 수 있는지**, 어떤 정보가 아직 확인되지 않았는지를 명확히 보여줘야 합니다. 접근성·안전의 핵심 정보는 무료로 유지합니다. `100% 접근 가능`, `완전 무장애`처럼 보장을 암시하는 표현은 사용하지 마세요.

## 2. 현재 작업 위치와 원격 저장소

- **프로젝트 루트:** `C:\Users\최용우\Desktop\Toss\클리어루트`
- **원격 GitHub 저장소:** 아직 연결하지 않았습니다. 이 폴더는 로컬 Git 저장소이며, 현재 브랜치는 `master`입니다.
- **기존 MCP 원본:** 별도 프로젝트 `clearroute_mcp` 및 기존 GitHub `https://github.com/yw8837/clearroute-mcp`에 보존되어 있습니다. 이 폴더의 `backend/legacy/`는 추천 엔진 복사본입니다.
- **앱인토스 번들:** `clearroute.ait` — 로컬 빌드가 성공한 산출물입니다. 소스 변경 후에는 다시 생성해야 합니다.

## 3. 아키텍처

| 경로                     | 책임                                 | 수정 원칙                                                           |
| ------------------------ | ------------------------------------ | ------------------------------------------------------------------- |
| `src/`                   | React + TypeScript 앱 화면과 상태    | UI는 모바일 우선·라이트 모드·명확한 상태 문구로 구현합니다.         |
| `src/lib/api.ts`         | 프런트엔드의 유일한 서버 데이터 경계 | API 키를 넣지 말고 REST 응답 형식을 유지합니다.                     |
| `src/lib/platform.ts`    | 앱인토스/웹뷰 기능 어댑터            | 플랫폼 SDK 호출은 이 계층에만 추가합니다.                           |
| `backend/app/main.py`    | 독립 FastAPI REST API                | CORS·오류 처리·공개 API 경계를 관리합니다.                          |
| `backend/legacy/`        | 기존 공공데이터 추천 엔진            | 원본 로직을 함부로 바꾸지 말고, 변경 시 테스트와 근거를 추가합니다. |
| `apps-in-toss.config.ts` | 앱인토스 전용 설정                   | 콘솔의 `appName`, 앱 표시명, 아이콘과 일치해야 합니다.              |
| `docs/`                  | 인수·출시·수익화 문서                | 구현·정책 변경 시 함께 갱신합니다.                                  |

웹 버전은 `vite.web.config.ts`가 토스 패키지를 `src/web/`의 대체 구현으로 바꿔 만든다. 화면을 고치면 `npm run build`와 `npm run build:web`을 모두 확인한다. 현장 측정 항목은 `backend/app/measurement_standard.json` 한 곳에서만 고친다.

앱인토스에 종속되는 코드는 얇은 설정·어댑터 층으로 제한합니다. 그 외의 화면·도메인 모델·REST API는 표준 React/TypeScript/FastAPI로 유지해 일반 웹 또는 다른 앱 내 웹뷰로 옮길 수 있게 하세요.

## 4. 실행과 검증

```powershell
# 프런트엔드
npm install
Copy-Item .env.example .env.local
npm run dev
npm run lint
npm run build

# 백엔드 (Windows PowerShell)
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8080
```

`VITE_API_BASE_URL`이 비어 있으면 프런트엔드는 안전한 로컬 미리보기 데이터로 동작합니다. 실제 API를 쓰려면 `VITE_API_BASE_URL=http://localhost:8080` 또는 배포된 HTTPS 주소를 설정합니다.

## 5. 보안과 데이터 원칙

- `DATA_KEY`, `KAKAO_KEY`, `SUPABASE_PW` 등 비밀 값은 **오직** `backend/.env` 또는 배포 환경변수에 보관합니다.
- `.env`와 인증서·개인정보는 Git에 커밋하거나 프런트엔드 번들에 포함하지 않습니다.
- CORS 운영값은 실제 프런트엔드 도메인만 허용합니다.
- 장소별 **출처, 확인일, 확인된 항목, 미확인 항목**을 구분합니다. 정보 없음은 이용 가능으로 추정하지 않습니다.
- 저장 코스는 현재 브라우저 저장소를 사용합니다. 기기 변경 후에도 보존하려면 토스 사용자 식별키와 독립 서버 저장을 연동해야 합니다.

## 6. UI/UX 필수 원칙

사용자 제공 `UIUX_레퍼런스_조사_2026-07-30.md`와 `docs/UIUX_IMPLEMENTATION_PLAN.md`를 참고합니다.

1. 장애명·질환이 아니라 **필요한 편의**를 선택하게 합니다.
2. 신뢰 상태는 `검증됨`, `일부 확인`, `정보 부족`, `이용 어려움`을 **아이콘+문구**로 표시합니다. 색상만 사용하지 않습니다.
3. 본문은 16px 이상, 주요 버튼은 48px 이상, 터치 영역은 최소 44×44px을 목표로 합니다.
4. 지도만 제공하지 않고 목록에서도 동일한 핵심 정보를 제공합니다.
5. 대중교통을 기본으로, 도보·택시를 선택지로 함께 제공합니다.
6. 첫 화면에 강제 바텀시트·전면 광고·프로필 작성을 넣지 않습니다. 승인된 하단 배너는 본문을 덮지 않는 전용 영역에만 표시합니다.
7. 앱인토스의 라이트 모드와 TDS 사용 원칙을 준수합니다.

## 7. 다음 구현 우선순위

| 우선순위 | 작업                         | 완료 조건                                                        |
| -------- | ---------------------------- | ---------------------------------------------------------------- |
| P0       | 필요한 편의 기반 프로필 확장 | 계단 없는 출입·엘리베이터·화장실·수유실 등 선택 및 건너뛰기 제공 |
| P0       | 신뢰 상태 모델               | 검증 범위와 미확인 항목을 장소 카드·상세에 표시                  |
| P1       | 장소 목록·상세               | 4~6개 결과, 조건 일치 근거, 출처·확인일, 이동 선택지를 표시      |
| P1       | 저장 구조 고도화             | 코스와 찜 장소를 분리하고 서버 동기화 설계                       |
| P2       | 실제 지도·현장 제보          | 목록 접근성을 유지하고, 제보·공공데이터 출처를 분리              |
| P3       | 제휴·B2G/B2B                 | 외부 공식 링크부터 시작하고 직접 판매 전 규제 검토               |

## 8. 앱인토스 콘솔 업로드·테스트 요약

1. 앱인토스 콘솔에서 워크스페이스를 만들고 **비게임 앱**을 등록합니다.
2. 콘솔에서 확정한 변경 불가 `appName`을 `apps-in-toss.config.ts`의 `appName`과 정확히 일치시킵니다. 표시명·아이콘도 맞춥니다.
3. 프로젝트 루트에서 `npm run build`를 실행해 최신 `clearroute.ait`를 생성합니다.
4. 콘솔의 **앱 출시/출시 관리**에서 번들을 업로드하고 QR 또는 테스트용 앱 스킴으로 토스 앱 실기기 테스트를 진행합니다.
5. 뒤로가기, 내비게이션, 네트워크 오류, 외부 지도 링크, 저장·공유, 조건별 결과를 Android/iOS에서 확인합니다.
6. 모든 테스트가 끝난 뒤 콘솔에서 출시 검수를 요청합니다. 검수 전 반드시 `docs/RELEASE_CHECKLIST.md`를 완료합니다.

공식 문서:

- https://developers-apps-in-toss.toss.im/ai-vibe-coding/tutorials/webview
- https://developers-apps-in-toss.toss.im/guide/operation/toss
- https://developers-apps-in-toss.toss.im/guide/operation/deploy
- https://developers-apps-in-toss.toss.im/checklist/app-nongame

## 9. 작업 완료 전 체크

```powershell
npm run lint
npm run build
git status
git add .
git commit -m "feat: concise description"
```

새 기능을 추가하면 README·출시 체크리스트·이 문서에서 관련 부분도 갱신합니다. 변경 범위가 크거나 외부 계정·결제·콘솔 업로드가 필요하면 사용자에게 먼저 알립니다.

---

**AI에게:** 모호한 요구는 클리어루트의 핵심 원칙인 "근거를 함께 보여주는 무장애 여행"에 맞게 해석하세요. 안전 정보와 개인정보를 우선하며, 기존 기능을 깨지 않도록 작은 단위로 구현·검증·커밋하세요.
