# 클리어루트 프로젝트 컨텍스트

> **AI·개발자용 시작 문서입니다.** 이 폴더를 열었다면, 코드를 바꾸기 전에 이 문서와 `README.md`, `docs/RELEASE_CHECKLIST.md`를 순서대로 읽으세요.

> **2026-09-30 운영 변경 (이 문서의 과거 Railway 설명보다 우선):** 실제 체크아웃은 `D:\Toss\클리어루트`, 운영 API는 `https://clearroute-api.bsfire1237.workers.dev`입니다. 배포는 `cloudflare/wrangler.jsonc` + `backend/Dockerfile`, 인증값은 Worker Secrets, DB는 기존 Supabase를 유지합니다. Node.js 24 이상에서 `npm ci`를 사용하세요. 새 인수 절차는 `docs/CLOUDFLARE_DEPLOYMENT.md`, 업로드 문구는 `docs/출시_안내_20260930.md`입니다. Railway는 체험 만료로 중단됐으며 이전 AIT는 자동으로 새 서버를 사용하지 않습니다. 별도의 `clear_R`·`safe_R` 및 Cloudflare 생일비디오 리소스를 건드리지 마세요. 알림 예약 작업은 이번 이전에서 활성화하지 않았습니다.

## 1. 제품과 목표

클리어루트는 휠체어 이용자, 영유아·유모차 동반 가족, 임산부, 고령자가 **실제로 이동 가능한 여행 장소와 동선**을 찾도록 돕는 앱인토스 비게임 미니앱입니다.

> 핵심 문구: **갈 수 있는 여행만, 클리어루트.**

서비스는 장소 수를 많이 보여주는 대신 사용자의 조건에 맞는지, **왜 갈 수 있는지**, 어떤 정보가 아직 확인되지 않았는지를 명확히 보여줘야 합니다. 접근성·안전의 핵심 정보는 무료로 유지합니다. `100% 접근 가능`, `완전 무장애`처럼 보장을 암시하는 표현은 사용하지 마세요.

## 2. 현재 작업 위치와 원격 저장소

- **프로젝트 루트:** `C:\Users\최용우\Desktop\Toss\클리어루트`
- **원격 GitHub 저장소:** `https://github.com/yw8837/clear-toss` (비공개). 기본 브랜치는 `master`이며 모든 수정은 이 저장소에 커밋·푸시합니다.
- **기존 MCP 원본:** 별도 프로젝트 `clearroute_mcp` 및 기존 GitHub `https://github.com/yw8837/clearroute-mcp`에 보존되어 있습니다. 이 폴더의 `backend/legacy/`는 추천 엔진 복사본입니다.
- **앱인토스 번들:** `clearroute.ait` — 통합 코드가 운영 API 주소로 빌드되는 것까지 검증했습니다. 그러나 토스 로그인·알림 동의문·Railway 설정이 끝나기 전에는 업로드하지 않습니다. 최종 콘솔 값을 넣어 다시 빌드한 산출물만 새 버전으로 등록합니다. 최신 콘솔 상태는 작업 시작 전에 반드시 확인합니다.

## 3. 아키텍처

| 경로                                 | 책임                                 | 수정 원칙                                                           |
| ------------------------------------ | ------------------------------------ | ------------------------------------------------------------------- |
| `src/`                               | React + TypeScript 앱 화면과 상태    | UI는 모바일 우선·라이트 모드·명확한 상태 문구로 구현합니다.         |
| `src/lib/api.ts`                     | 프런트엔드의 유일한 서버 데이터 경계 | API 키를 넣지 말고 REST 응답 형식을 유지합니다.                     |
| `src/lib/platform.ts`                | 앱인토스/웹뷰 기능 어댑터            | 플랫폼 SDK 호출은 이 계층에만 추가합니다.                           |
| `backend/app/main.py`                | 독립 FastAPI REST API                | CORS·오류 처리·로그인·저장·연결 해제 콜백 경계를 관리합니다.        |
| `backend/app/notification_worker.py` | Railway 예약 작업                    | 한 번 점검한 뒤 종료하며 API 서비스와 분리합니다.                   |
| `backend/app/toss_partner.py`        | 토스 파트너 API 격리                 | mTLS 개인키·AccessToken을 서버 밖으로 내보내지 않습니다.            |
| `backend/app/user_store.py`          | 세션·저장 여행 DB 계층               | 토스 필수 이름은 저장하지 않고 앱별 `userKey`만 사용합니다.         |
| `backend/legacy/`                    | 기존 공공데이터 추천 엔진            | 원본 로직을 함부로 바꾸지 말고, 변경 시 테스트와 근거를 추가합니다. |
| `apps-in-toss.config.ts`             | 앱인토스 전용 설정                   | 콘솔의 `appName`, 앱 표시명, 아이콘과 일치해야 합니다.              |
| `docs/`                              | 인수·출시·수익화 문서                | 구현·정책 변경 시 함께 갱신합니다.                                  |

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
- 새 통합본의 저장 여행은 토스 로그인 `userKey`와 서버 DB에 연결합니다. 브라우저 저장소에는 표시용 캐시만 두고 세션 만료·기기 연결 해제 시 즉시 비웁니다.
- 토스가 로그인 필수 항목으로 제공하는 이름은 복호화·이용·저장하지 않고 즉시 폐기합니다. 전화번호·이메일·CI는 요청하지 않으며, 앱별 `userKey`만 보관합니다. mTLS 인증서와 스마트 발송 템플릿은 Railway 비밀변수로만 관리합니다.

## 6. UI/UX 필수 원칙

사용자 제공 `UIUX_레퍼런스_조사_2026-07-30.md`와 `docs/UIUX_IMPLEMENTATION_PLAN.md`를 참고합니다.

1. 장애명·질환이 아니라 **필요한 편의**를 선택하게 합니다.
2. 신뢰 상태는 `검증됨`, `일부 확인`, `정보 부족`, `이용 어려움`을 **아이콘+문구**로 표시합니다. 색상만 사용하지 않습니다.
3. 본문은 16px 이상, 주요 버튼은 48px 이상, 터치 영역은 최소 44×44px을 목표로 합니다.
4. 지도만 제공하지 않고 목록에서도 동일한 핵심 정보를 제공합니다.
5. 대중교통을 기본으로, 도보·택시를 선택지로 함께 제공합니다.
6. 첫 화면에 강제 바텀시트·전면 광고·프로필 작성을 넣지 않습니다. 승인된 하단 배너는 본문을 덮지 않는 전용 영역에만 표시합니다.
7. 앱인토스의 라이트 모드와 TDS 사용 원칙을 준수합니다.

## 7. 다음 작업 우선순위

다음 작업은 반드시 [다음 통합 업데이트 체크리스트](docs/다음_업데이트_보안_사업자_체크리스트.md)를 먼저 읽습니다. 코드 구현과 자동 검증은 완료됐으며, 남은 일은 비밀값 교체·앱인토스 콘솔 승인·Railway 활성화·최종 번들 재빌드입니다.

| 우선순위 | 작업                                 | 완료 조건                                                                                 |
| -------- | ------------------------------------ | ----------------------------------------------------------------------------------------- |
| P0       | 외부 API 키·Supabase 비밀번호 재발급 | Railway API·알림 작업 변수 교체, 기존 값 폐기, 운영 API 전수검사 통과                     |
| P0       | 토스 로그인 준비                     | 약관·mTLS·연결 해제 콜백 등록, `/api/v1/auth/status`의 `loginEnabled=true`                |
| P0       | 스마트 발송 준비                     | 알림 동의문·날씨·장소 템플릿 승인, `messagingEnabled=true`                                |
| P0       | Railway 예약 서비스                  | `python -m app.notification_worker`, `0 0,12 * * *`, 수동 실행 `failed: 0`                |
| P0       | 최종 통합 번들                       | 승인된 알림 동의문 코드로 재빌드, 실기기 QR 전수검사, 새 버전 등록                        |
| P0       | 주요 기능 URL                        | 출시 뒤 `check`·`report`·`guide`가 각 화면 직접 진입                                      |
| P0       | 배너 광고 운영 전환                  | 모든 일반 화면 하단 고정 1개·실패 시 숨김 구현 유지, 콘솔 운영 광고 그룹 ID로 실기기 검증 |
| P1       | 결제                                 | 실제 사용자 반응과 유료 가치 확인 뒤 별도 업데이트로 기획                                 |
| P2       | 현장 제보 고도화                     | 목록 접근성을 유지하고 제보·공공데이터 출처를 분리                                        |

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
