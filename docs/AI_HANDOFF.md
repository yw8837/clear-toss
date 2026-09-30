# 다른 AI·개발자 인수 안내

> **최신 운영 인수:** [Cloudflare 배포 안내](CLOUDFLARE_DEPLOYMENT.md)와 [2026-09-30 출시 안내](출시_안내_20260930.md)를 먼저 읽으세요. Railway 대신 Cloudflare를 사용하며 기존 DB·로그인·광고를 유지합니다. 새 AIT의 토스 등록·출시와 콜백/약관 URL 교체는 별도 확인이 필요합니다.

## 가장 먼저 읽을 파일

1. `AGENTS.md` — 제품·보안·수정 원칙
2. `README.md` — 현재 통합 업데이트와 실행·검증 구조
3. `docs/다음_업데이트_보안_사업자_체크리스트.md` — 남은 사용자·콘솔·Railway 작업 순서
4. `docs/BACKEND_DEPLOYMENT.md` — mTLS·연결 해제 콜백·스마트 발송·예약 서비스
5. `docs/통합업데이트_검증기록_20260823.md` — 자동·브라우저·운영 API 검증 결과
6. `src/lib/api.ts` — 프런트와 백엔드의 유일한 HTTP 경계
7. `src/lib/platform.ts` — 앱인토스 로그인·알림 동의·공유·지도 어댑터
8. `backend/app/main.py` — 로그인·저장·콜백·추천·제보 API
9. `backend/app/notification_worker.py` — Railway 예약 변경 감지 작업
10. `docs/RELEASE_CHECKLIST.md` — 최종 출시 전 누락 방지

## 현재 구현 상태

기존 체크리스트 보완 기능과 이번 기능을 한 코드베이스에 통합했다. 운영 API 주소를 사용한 `clearroute.ait` 생성까지 통과했지만, **토스 로그인·스마트 발송 승인과 Railway 환경변수 설정 전에는 이 번들을 출시하지 않는다.** 최종 알림 동의문 `templateCode`를 넣어 다시 만든 `.ait`만 등록한다.

| 영역 | 상태 |
| --- | --- |
| 익명 식별키·직접 진입·TDS 모달·공유·확대 제한 | 완료·회귀 검사 통과 |
| 토스 로그인·내부 세션·계정별 저장 | 완료, 콘솔·mTLS 활성화 대기 |
| 지도 비연결 2회·3회째 로그인 | 완료 |
| 공유 비로그인 | 유지 |
| 날씨·접근성 변경 알림 | 작업·중복 방지·실패 재시도 완료, 템플릿 승인 대기 |
| 주변 숙소 | 접근성 숙소 우선, 카카오 일반 숙소 보완 완료 |
| 설정·검색창 안내문 | 완료 |
| 보안 | 세션 캐시 삭제·저장 크기 제한·연결 해제 콜백 완료 |

## 변경 원칙

- `backend/legacy/`는 기존 추천 로직의 복사본이다. 응답 계약을 깨지 말고 테스트를 추가한다.
- 프런트는 API 키·mTLS 키·토스 AccessToken을 절대 읽지 않는다. 외부 API는 백엔드 경계 뒤에 둔다.
- 토스 SDK 호출은 `src/lib/platform.ts`에만 추가한다.
- 토스 로그인 필수 이름 항목은 서버 응답에서 즉시 폐기하고 복호화·이용·저장하지 않는다. 전화번호·이메일·CI는 요청하지 않으며, 앱별 `userKey`와 사용자가 저장한 여행만 보관한다.
- 계정 저장은 브라우저에 표시용 캐시만 두고 세션 만료·연결 해제 때 즉시 삭제한다.
- 알림 동의 거부나 발송 실패가 검색·저장·지도·공유를 막지 않게 유지한다.
- 접근성 확인 숙소와 일반 숙소를 섞지 말고 일반 숙소에는 `접근성 미확인`을 표시한다.

## 다음 작업 우선순위

| 우선순위 | 작업 | 완료 조건 |
| --- | --- | --- |
| P0 | 노출 이력 API 키·DB 비밀번호 재발급 | Railway API·알림 서비스 교체, 기존 값 폐기 |
| P0 | 운영 API 재배포·검사 | `python backend/scripts/smoke_release_api.py` PASS |
| P0 | 토스 로그인 콘솔 설정 | 약관·mTLS·콜백 Basic Auth 등록 |
| P0 | 스마트 발송 승인 | 알림 동의문·날씨·장소 템플릿 승인 |
| P0 | Railway 환경변수 활성화 | `/api/v1/auth/status`의 두 값이 `true` |
| P0 | `clearroute-alert-worker` 생성 | `python -m app.notification_worker`, `0 0,12 * * *`, 수동 실행 `failed: 0` |
| P0 | 최종 `.ait` 재빌드 | 승인된 `VITE_TOSS_NOTIFICATION_TEMPLATE_CODE` 포함, QR 실기기 검사 |
| P0 | 새 버전 등록·검토·출시 | 저장·지도 3회·공유·알림·숙소·설정 전부 정상 |
| P0 | 주요 기능 URL 반영 | `check`·`report`·`guide` 직접 진입 |
| P1 | 광고·결제 | 사업자 자격과 사용자 반응 확인 후 별도 설계 |

## 검증 명령

```bash
npm run lint
npm run typecheck
python3 -m compileall -q backend/app backend/legacy backend/scripts
python3 backend/scripts/test_auth_saved_api.py
python3 backend/scripts/test_notification_worker.py
python3 backend/scripts/test_nearby_stays.py
AUDIT_URL=http://127.0.0.1:4173 node scripts/audit-spacing.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-saved-flow.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-integrated-flow.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-entry-routes.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-console-clean.mjs
python3 backend/scripts/smoke_release_api.py
```

실제 비밀값은 문서·Git·이슈·채팅에 남기지 않는다. 콘솔 화면을 공유할 때도 인증서·토큰·환경변수 값이 보이지 않게 한다.
