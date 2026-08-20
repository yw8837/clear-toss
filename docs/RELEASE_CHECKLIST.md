# 앱인토스 출시 체크리스트

## 콘솔과 번들

- [ ] 콘솔 워크스페이스·비게임 앱을 등록하고 `appName`을 확정했다.
- [ ] `apps-in-toss.config.ts`의 `appName`, 표시명, 아이콘이 콘솔 정보와 일치한다.
- [ ] `npm run typecheck`와 `npm run lint`가 통과했다.
- [ ] 실제 HTTPS API 주소를 설정한 뒤 `npm run build`로 최신 `.ait` 파일을 생성했다. (API 주소가 없으면 빌드가 차단됨)
- [ ] 샌드박스와 토스 앱의 QR 테스트를 실제 기기에서 완료했다.

## 기능과 UX

- [ ] 최초 진입 시 강제 바텀시트·광고·권한 요청이 없다.
- [ ] 플랫폼 내비게이션 바와 뒤로가기 동작을 실제 기기에서 검증했다.
- [ ] 네트워크 오류, 결과 없음, 저장 실패의 사용자 안내가 이해하기 쉽다.
- [ ] 현재 위치 권한을 추가한다면 거절해도 지역 입력 검색은 계속 동작한다.
- [ ] 다크 모드가 아닌 라이트 모드에서 디자인을 점검했다.

## 데이터·보안

- [ ] 프런트 번들에 API 키·DB 비밀번호가 없다.
- [ ] `VITE_API_BASE_URL`이 실제 HTTPS API 주소로 설정되어 있고 운영 빌드가 데모 데이터로 폴백하지 않는다.
- [ ] 프로덕션 CORS는 실제 프런트 도메인만 허용한다.
- [ ] 백엔드 필수 비밀값(`DATA_KEY`, `KAKAO_KEY`, `SOOYU_KEY`, `SUPABASE_PW`)을 새로 발급해 환경변수로 주입했다.
- [ ] 보존된 `backend/legacy/` 안의 과거 하드코딩 키·비밀번호를 폐기했거나 출시 이미지에서 제거했다.
- [ ] `npm audit`와 Python 의존성 보안 검사를 통과했다.
- [ ] 배포된 HTTPS API의 `/healthz`와 추천 API를 실제 주소로 확인했다.
- [ ] 장소별 근거·출처·갱신일과 미확인 항목을 표시한다.
- [ ] "100% 보장" 대신 방문 전 재확인 안내를 제공한다.
- [ ] 개인정보 처리방침·문의 이메일·운영자 정보를 콘솔 요구사항에 맞춰 준비했다.

## 수익화 순서

초기 릴리스는 핵심 접근성·안전 정보를 무료로 유지하고 광고 없이 검색·코스·저장·공유 행동을 검증한다. 이후 외부 공식 예약 링크와 제휴 전환을 도입하고, 중기적으로 지자체·시설 대상 데이터 대시보드·API를 검토한다. 직접 여행 상품을 알선하거나 판매하기 전에는 별도의 법률·등록 요건을 검토한다.

## 공식 참고

- 기존 웹 프로젝트 SDK 연동: https://developers-apps-in-toss.toss.im/ai-vibe-coding/tutorials/webview
- 비게임 출시 가이드: https://developers-apps-in-toss.toss.im/checklist/app-nongame
- API 및 SDK 개요: https://developers-apps-in-toss.toss.im/documentation
