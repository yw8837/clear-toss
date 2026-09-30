# Cloudflare 운영 배포·인수 (2026-09-30)

## 현재 구성

- 저장소: `https://github.com/yw8837/clear-toss`, 브랜치 `master`.
- 현재 PC 체크아웃: `D:\Toss\클리어루트`. 별도 웹 버전 `clear_R`, `safe_R`와 혼동하지 않는다.
- 운영 API: `https://clearroute-api.bsfire1237.workers.dev`.
- Worker: `clearroute-api`; Container: `clearroute-api-clearrouteapi`.
- Container application ID: `a03412ce-fb9b-4bf0-af95-1fc742d74d4f`.
- `cloudflare/wrangler.jsonc` → `backend/Dockerfile` → 기존 FastAPI. DB는 기존 Supabase 그대로 사용한다.
- Container SDK `0.3.7`, Wrangler `4.144.0` 고정. 프런트는 기존 lockfile의 앱인토스 SDK `3.0.3` 유지.
- 최대 1개 basic 인스턴스, 요청이 없으면 5분 후 정지. 주기적 추천 예열은 끈다.
- 이 설정은 과금의 절대 상한이 아니다. 기존 Workers Paid 기본 요금 외 포함량 초과 시 Container 사용량 과금이 가능하다. [공식 요금](https://developers.cloudflare.com/containers/platform/pricing/)과 계정 사용량을 확인한다.

Railway의 기존 호스트는 플랫폼 404와 `x-railway-fallback:true`를 반환했고 재배포도 체험 만료로 거부됐다. 기존 미니앱에는 이 호스트가 내장돼 있어 `Failed to fetch`가 발생했다. SDK 버전을 바꾸는 것으로 해결되는 장애가 아니었다.

## 비밀변수

기존 Railway 운영값에서 다음 9개 이름만 메모리·표준입력으로 Worker Secrets에 이전했다. 값을 문서·Git·명령행 인수에 남기지 않는다.

`DATA_KEY`, `KAKAO_KEY`, `SOOYU_KEY`, `SUPABASE_PW`, `TOSS_LOGIN_ENABLED`, `TOSS_MTLS_CERT_PEM`, `TOSS_MTLS_KEY_PEM`, `TOSS_UNLINK_CALLBACK_AUTH`, `SESSION_TTL_DAYS`.

환경 전체를 복사하지 않는다. Railway 메타데이터, Cloudflare 바인딩, 다른 프로젝트 비밀변수는 컨테이너로 보내지 않는다. 공개 설정은 `wrangler.jsonc`에서 관리하며, 실제 `env` 전달도 `gateway.mjs`의 허용 목록으로 제한한다. 필요한 추가 변수는 목록과 테스트를 함께 변경한다.

`FORWARDED_ALLOW_IPS=*`는 **Worker를 통해서만 접근하는 사설 컨테이너** 전제다. Worker가 전달 IP 체인을 지우고 Cloudflare의 클라이언트 IP만 전달한다. 외부 직접 포트를 열지 않는다. 클라이언트가 SDK 대상 포트를 바꾸는 `cf-container-target-port` 헤더도 제거한다.

## 다른 PC에서 재배포

필수: Node.js 24 이상, npm, Linux 컨테이너를 빌드할 Docker, 이 계정의 Cloudflare 접근 권한.

```sh
npm ci
npm --prefix cloudflare ci
cd cloudflare
npx wrangler login
npm test
npm run deploy
```

기존 Worker에 배포하면 이미 저장된 Secrets를 유지한다. 새로운 계정/새 Worker로 옮길 때는 별도로 Secrets를 준비해야 한다. `.env.local`은 Git에 없으므로 `.env.example`을 복사하고 운영 API 주소·광고 live 설정을 지정한다. 인증키를 `VITE_*`에 넣지 않는다.

이 PC는 Docker Desktop 오류 때문에 WSL Ubuntu Docker로 배포했다. Node/Wrangler 임시 빌드 도구는 `/home/yongwoo/.cache/clearroute-migration/`에 있으며 사용자 전역 Docker 설정을 초기화하지 않았다. WSL의 기존 Docker 설정이 Windows credential helper를 참조한다면, 전용 `DOCKER_CONFIG`를 사용하고 디렉터리 700·파일 600 권한으로 보호한다. NTFS 경로에서 Docker 빌드 메타데이터 탐색이 지연될 때 `BUILDX_GIT_INFO=false`를 사용할 수 있다. 이 PC 전용 경로는 다른 PC의 필수 조건이 아니다.

## 검증

```sh
npm run lint
npm run typecheck
npm run check:ads
node --test scripts/api-network.test.mjs
node --test cloudflare/test/gateway.test.mjs
python backend/scripts/smoke_release_api.py
npm run build
```

빌드 화면의 실제 검색·추천은 `scripts/check-cloudflare-browser.py --dist dist`로 확인한다. Python Playwright와 설치된 Chrome이 필요하다. 토스 도메인에 빌드 파일만 가상 제공하며 API는 실제 Cloudflare 주소를 호출하므로 브라우저 CORS도 검증한다. 개인 브라우저 프로필을 쓰거나 운영 UI를 업로드하지 않는다.

2026-09-30 확인:

- 게이트웨이 15개, 프런트 네트워크 4개 테스트 통과. 포트 헤더와 SDK가 반환하는 오류 응답에 대한 별도 리뷰 지적 2개를 수정했다.
- 백엔드 회귀 검사 7개 통과. lint·typecheck·광고 정적 검사·운영 AIT 빌드 통과.
- 실서버 스모크 8개: health, 보안 헤더, 토스 CORS, 부산 추천, 국립중앙박물관 정확 목적지, 장소 검색, 짧은 검색 입력 422, 빈 제보 입력 422.
- 첫 기동 health 약 4.9초, 이후 박물관 검색 약 1.4초/5건. 측정 시점 값이며 속도 보장이 아니다.
- 빌드 화면에서 `/check` → 찾기 → 결과 5건 → 장소 선택 → 실제 추천 성공.
- `loginEnabled=true`, `messagingEnabled=false`; `/terms`, `/privacy` HTTP 200.
- 실제 토스 인가 코드를 사용하는 로그인·저장·운영 광고 실기기 검증은 별도 QR에서 필요하다. `loginEnabled=true`만으로 로그인 전체 성공을 단정하지 않는다.
- DB 데이터 삭제/이관, 인증서 재발급, 생일비디오 리소스 변경은 하지 않았다. 알림 예약 발송은 새로 켜지 않았다.

## 출시와 콜백

반드시 [출시 안내](출시_안내_20260930.md)의 AIT와 URL을 사용한다. 서버 이동만으로 이전 출시본은 복구되지 않는다. 콘솔의 연결 해제 콜백·약관 URL도 새 주소로 바꿔야 한다. Basic Auth 값과 기존 HTTP 메서드는 그대로 유지한다.

## 장애·롤백

1. `/healthz`, 장소검색, 토스 Origin OPTIONS 순서로 확인한다. 휴면 직후는 35초까지 기다릴 수 있다.
2. Worker와 Container 양쪽 상태를 확인한다. SDK의 문자열 오류는 내부 정보를 감춘 JSON 503 + CORS + `Retry-After`로 변환된다. FastAPI의 정상 JSON 401/429/503 의미는 유지한다.
3. Worker 버전과 Container 이미지 버전은 별개다. 게이트웨이만 되돌릴 때 이미지 호환성을 확인하고, 백엔드를 되돌릴 때는 검증된 Git 버전의 이미지도 다시 배포한다. 과거 Worker 버전만 되돌렸다고 Container까지 복원됐다고 간주하지 않는다.
4. 기존 Railway AIT는 백업용일 뿐, 체험 만료 서버가 복구되지 않은 상태에서 유효한 서비스 롤백본은 아니다. Cloudflare 주소를 유지한 마지막 검증 코드를 재빌드한다.

공식 배포 절차: [Containers 배포 안내](https://developers.cloudflare.com/containers/guides/deploy/), [환경변수와 Secrets](https://developers.cloudflare.com/containers/examples/env-vars-and-secrets/).
