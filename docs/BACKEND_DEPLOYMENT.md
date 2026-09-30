# 클리어루트 백엔드·알림 작업 Railway 배포

> **과거 구성 문서입니다.** 2026-09-30 Railway 체험 만료 후 API를 Cloudflare로 이전했습니다. 현재 주소·배포·비밀변수·콜백은 [Cloudflare 배포 안내](CLOUDFLARE_DEPLOYMENT.md)를 따릅니다. 아래 Railway 예약 발송 설명은 현재 가동을 의미하지 않습니다.

클리어루트는 `backend/`의 한 Docker 이미지로 **HTTPS API 서비스**와 **하루 두 번 실행되는 알림 점검 서비스**를 운영합니다. 두 서비스는 같은 GitHub 저장소와 Supabase를 사용하지만 실행 명령을 분리합니다. 알림 작업이 실패해도 검색 API는 영향을 받지 않습니다.

## 1. API 서비스

| 항목 | 값 |
| --- | --- |
| Railway 서비스 루트 | `backend` |
| Dockerfile | `backend/Dockerfile` |
| 시작 명령 | Dockerfile 기본 명령 사용 |
| 포트 | `8080` |
| 헬스체크 | `/healthz` |
| 운영 주소 | `https://clearroute-api-production.up.railway.app` |

핵심 검색 기능에는 다음 서버 환경변수가 필요합니다.

```env
DATA_KEY=한국관광공사_API_키
KAKAO_KEY=카카오_REST_API_키
SOOYU_KEY=수유정보알리미_API_키
SUPABASE_HOST=Supabase_pooler_host
SUPABASE_PORT=5432
SUPABASE_USER=postgres.project_ref
SUPABASE_DB=postgres
SUPABASE_PW=Supabase_비밀번호
CORS_ALLOW_ORIGINS=https://clearroute.web.tossmini.com,https://clearroute.private-web.tossmini.com,https://apps-in-toss.toss.im
ENABLE_API_DOCS=false
```

비밀 값은 GitHub와 `VITE_` 환경변수에 넣지 않습니다. 과거 Git 이력에 노출된 `DATA_KEY`, `KAKAO_KEY`, `SOOYU_KEY`, `SUPABASE_PW`는 재발급 후 Railway에서 교체해야 합니다.

## 2. 토스 로그인과 연결 해제 콜백

토스 로그인은 클라이언트에서 일회성 인가 코드를 받고, 백엔드가 mTLS로 토큰 교환과 `userKey` 조회를 수행합니다. AccessToken과 mTLS 개인키는 프런트에 전달하지 않습니다.[1]

```env
TOSS_LOGIN_ENABLED=true
TOSS_MTLS_CERT_PEM=-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----
TOSS_MTLS_KEY_PEM=-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----
SESSION_TTL_DAYS=90
```

앱인토스 콘솔의 로그인 연결 해제 콜백 URL은 다음으로 등록합니다.

```text
https://clearroute-api-production.up.railway.app/api/v1/auth/toss/unlink
```

토스 로그인 서비스 약관과 개인정보 처리방침은 같은 운영 서버의 공개 URL을 사용합니다.

```text
https://clearroute-api-production.up.railway.app/terms
https://clearroute-api-production.up.railway.app/privacy
```

콜백은 GET과 POST를 모두 지원합니다. 콘솔에는 임의의 `사용자명:비밀번호` 원문을 입력하고, Railway에는 같은 값을 Base64로 인코딩한 `Basic <인코딩값>` 전체를 저장합니다.
앱인토스 콘솔의 콜백 테스트는 브라우저에서 실행되므로 `https://apps-in-toss.toss.im`도 CORS 허용 목록에 유지합니다.

```powershell
$plain = "clearroute:충분히_긴_랜덤_비밀번호"
$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($plain))
"Basic $encoded"
```

```env
TOSS_UNLINK_CALLBACK_AUTH=Basic 위에서_만든_base64_문자열
```

토스 앱 설정에서 연결 해제, 약관 철회, 토스 회원 탈퇴가 발생하면 콜백이 해당 사용자의 클리어루트 세션과 저장 여행을 삭제합니다.[1]

## 3. 스마트 발송

날씨 변화와 장소 접근성 정보 업데이트는 사용자가 동의한 경우에만 발송합니다. 앱인토스 콘솔에서 **알림 동의문 1개**, **날씨 변화 템플릿 1개**, **장소 정보 업데이트 템플릿 1개**를 만들고 검수 승인을 받아야 합니다.[2]

```env
TOSS_MESSAGING_ENABLED=true
TOSS_WEATHER_TEMPLATE_CODE=승인된_날씨_templateSetCode
TOSS_PLACE_TEMPLATE_CODE=승인된_장소정보_templateSetCode
ALERT_MAX_MESSAGES_PER_USER=2
```

프런트 번들에는 비밀값이 아닌 알림 동의문의 `templateCode`만 넣습니다.

```env
VITE_TOSS_NOTIFICATION_TEMPLATE_CODE=승인된_알림동의문_templateCode
```

알림을 거부하거나 콘솔 설정이 아직 끝나지 않아도 검색·저장·지도·공유는 계속 동작합니다.

## 4. Railway 예약 서비스

API 서비스와 같은 저장소에서 두 번째 Railway 서비스를 만듭니다. 서비스 이름은 `clearroute-alert-worker`를 권장합니다.

| 항목 | 값 |
| --- | --- |
| 서비스 루트 | `backend` |
| 빌드 방식 | 같은 `backend/Dockerfile` |
| 시작 명령 | `python -m app.notification_worker` |
| 예약 | `0 0,12 * * *` |
| 시간 기준 | UTC, 한국시간 매일 09:00·21:00 |
| 재시작 정책 | 실패 시만 또는 사용 안 함 |

Railway 예약 작업은 예약 시각에 프로세스를 시작하고, 작업이 끝나면 종료돼야 합니다. `notification_worker`는 한 번 점검한 뒤 종료하도록 구현되어 있습니다. 예약은 UTC 기준이며 분 단위 정시 실행이 보장되지는 않습니다.[3]

예약 서비스에는 API 서비스와 동일한 Supabase·공공 API·카카오·mTLS·스마트 발송 환경변수를 넣습니다. `PORT`와 CORS는 작업 실행에는 필요하지 않습니다.

## 5. 배포 후 확인

API 서비스를 재배포한 뒤 다음을 확인합니다.

```powershell
$API_URL = "https://clearroute-api-production.up.railway.app"
Invoke-WebRequest "$API_URL/healthz" -UseBasicParsing
Invoke-WebRequest "$API_URL/api/v1/auth/status" -UseBasicParsing
Invoke-WebRequest "$API_URL/api/v1/trips/recommend?region=강릉&needs=휠체어" -UseBasicParsing
```

`/api/v1/auth/status`의 `loginEnabled`와 `messagingEnabled`가 모두 `true`여야 로그인·알림 설정이 활성화됩니다. 예약 서비스는 Railway에서 **Run now**로 한 번 실행하고, 로그의 JSON 결과에서 `checked`, `sent`, `failed`를 확인합니다. 첫 실행은 변경 기준선만 만들기 때문에 정상적으로 `sent: 0`일 수 있습니다.

## 6. 앱인토스 번들 생성

프로젝트 루트에서 운영 API 주소와 승인된 알림 동의문 코드를 넣고 빌드합니다.

```powershell
$env:VITE_API_BASE_URL="https://clearroute-api-production.up.railway.app"
$env:VITE_TOSS_NOTIFICATION_TEMPLATE_CODE="승인된_알림동의문_templateCode"
npm run lint
npm run typecheck
npm run build
```

생성된 `clearroute.ait`를 QR 테스트한 뒤 앱인토스 콘솔에 새 버전으로 등록합니다. 운영 API 주소가 바뀌거나 알림 동의문 코드가 달라지면 `.ait`를 다시 만들어야 합니다.

## References

[1]: https://developers-apps-in-toss.toss.im/documentation/common/authentication/toss-login "토스 로그인 — 앱인토스 개발자센터"
[2]: https://developers-apps-in-toss.toss.im/documentation/common/growth/smart-message "스마트 발송 — 앱인토스 개발자센터"
[3]: https://docs.railway.com/cron-jobs "Railway Cron Jobs"
