# 클리어루트 백엔드 HTTPS 배포

앱인토스 앱은 라이브 환경에서 HTTP API를 사용할 수 없으므로, `backend/`를 Docker 서비스로 배포하고 플랫폼이 제공하는 HTTPS 주소를 프런트엔드에 연결합니다. Render, Railway, Fly.io, Google Cloud Run 등 Dockerfile을 지원하는 호스팅을 사용할 수 있습니다.

## 1. 배포 서비스 설정

- 서비스 루트: `backend`
- 빌드 파일: `backend/Dockerfile`
- 포트: `8080`
- 헬스체크: `/healthz`
- 시작 명령: Dockerfile의 기본 명령 사용

배포 환경변수에는 `backend/.env.example`의 값을 넣습니다.

```env
DATA_KEY=실제_한국관광공사_API_키
KAKAO_KEY=실제_카카오_REST_API_키
SOOYU_KEY=실제_수유정보알리미_API_키
SUPABASE_URL=https://실제프로젝트.supabase.co
SUPABASE_PW=실제_서버용_비밀번호
CORS_ALLOW_ORIGINS=https://clearroute.web.tossmini.com,https://clearroute.private-web.tossmini.com
PORT=8080
ENABLE_API_DOCS=false
```

비밀 값은 GitHub나 프런트엔드 환경변수(`VITE_` 접두사)에 넣지 않습니다. `backend/legacy/`에 남아 있는 과거 기본 키는 노출된 것으로 간주하고 반드시 폐기·재발급한 뒤 환경변수로 주입하세요. 백엔드는 필수 비밀값이 없으면 추천 엔진을 실행하지 않습니다.

## 2. 배포 후 API 확인

발급된 HTTPS 주소를 `API_URL`에 넣고 확인합니다.

```powershell
$API_URL = "https://배포된-백엔드-주소"
Invoke-WebRequest "$API_URL/healthz" -UseBasicParsing
Invoke-WebRequest "$API_URL/api/v1/trips/recommend?region=강릉&needs=휠체어" -UseBasicParsing
```

두 요청이 정상 응답해야 합니다. 추천 API가 503이면 서버 로그에서 공공 API 키와 Supabase 설정을 먼저 확인합니다.

## 3. 프런트엔드에 연결

루트의 `.env.local` 또는 배포 빌드용 환경변수에 API 주소만 넣습니다.

```env
VITE_API_BASE_URL=https://배포된-백엔드-주소
```

그 뒤 프로젝트 루트에서 `npm run lint`와 `npm run build`를 다시 실행하고, 새로 생성된 `clearroute.ait`를 앱인토스 콘솔에 업로드합니다. `npm run build`는 실제 HTTPS API 주소가 없으면 운영 빌드를 차단합니다. 화면 미리보기만 필요하면 PowerShell에서 `$env:VITE_ALLOW_DEMO='true'; npm run build`를 사용할 수 있지만, 이 산출물은 업로드하지 않습니다. 백엔드 주소가 바뀌면 `.ait`도 다시 빌드해야 합니다.
