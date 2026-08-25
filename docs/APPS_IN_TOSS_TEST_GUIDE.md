# 클리어루트 앱인토스 `.ait` 업로드·테스트 가이드

이 문서는 `C:\Users\최용우\Desktop\Toss\클리어루트` 기준입니다. **콘솔 업로드·검토 요청·출시는 사용자 계정에서 발생하는 외부 작업이므로, 직접 화면에서 최종 확인한 뒤 진행하세요.**

## 0. 콘솔 앱을 먼저 등록

1. [앱인토스 콘솔](https://apps-in-toss.toss.im/)에 접속해 토스 비즈니스 회원으로 가입합니다.
2. 워크스페이스를 만들고 **앱 → 등록하기**에서 비게임 앱을 등록합니다.
3. 앱 이름은 `클리어루트`, 앱 유형은 **비게임**, 카테고리는 여행에 맞게 선택합니다.
4. `appName`을 신중히 정합니다. **한 번 등록한 appName은 변경할 수 없습니다.** 예: `clearroute`.
5. 앱 로고·설명·고객문의 이메일 등 앱 정보를 입력합니다. 로고는 정사각형 **600×600px PNG**, 투명 배경 없이 준비합니다.

## 1. 코드 설정을 콘솔 값에 맞추기

`apps-in-toss.config.ts`를 열어 콘솔 등록값과 완전히 일치시킵니다.

```ts
export default defineConfig({
  appName: "clearroute", // 콘솔에서 확정한 appName
  brand: {
    displayName: "클리어루트",
    primaryColor: "#247CFF",
    icon: "https://clearroute.web.tossmini.com/clearroute-icon-600.png",
  },
});
```

> 현재 번들은 `public/clearroute-icon-600.png`를 배포 호스트에서 제공하도록 설정했습니다. 콘솔에서 별도 아이콘 URL을 발급하거나 실제 appName이 다르면 `apps-in-toss.config.ts`의 값을 그 URL로 바꾼 뒤 다시 빌드하세요.

실제 API를 붙일 때는 `backend/.env`의 `CORS_ALLOW_ORIGINS`에 아래 두 도메인을 모두 넣습니다. SDK 3.x 기준입니다.

```env
CORS_ALLOW_ORIGINS=https://clearroute.web.tossmini.com,https://clearroute.private-web.tossmini.com
```

`clearroute`는 반드시 실제 appName으로 바꾸고, API는 HTTPS여야 합니다. 라이브 토스앱은 HTTP API를 차단합니다.

## 2. 최신 `.ait` 번들 만들기

PowerShell에서 프로젝트 폴더를 열고 다음을 실행합니다.

```powershell
cd "C:\Users\최용우\Desktop\Toss\클리어루트"
npm install
npm run typecheck
npm run lint
npm run build
Get-Item .\clearroute.ait
```

성공하면 프로젝트 최상단에 `clearroute.ait`가 생깁니다. 공식 제한은 **압축 해제 기준 100MB 이하**입니다. 현재 번들은 약 0.7MB입니다. 수정할 때마다 이전 `.ait`가 아니라 새로 빌드한 파일을 업로드하세요.

### 배너 광고가 포함된 번들

사업자·정산 정보 검토가 끝나면 앱인토스 콘솔의 인앱 광고 메뉴에서 **WebView 리스트형 배너 광고 그룹**을 1개 만듭니다. 발급된 광고 그룹 ID가 광고 네트워크에 등록되기까지 최대 2시간이 걸릴 수 있습니다.

개발과 QR 테스트에는 운영 ID를 사용하지 말고 공식 테스트 ID로 빌드합니다.

```powershell
$env:VITE_TOSS_BANNER_AD_MODE='test'
$env:VITE_TOSS_BANNER_AD_GROUP_ID='ait-ad-test-banner-id'
npm run build
```

검수를 요청할 실제 출시 번들은 콘솔 ID로 다시 만듭니다.

```powershell
$env:VITE_TOSS_BANNER_AD_MODE='live'
$env:VITE_TOSS_BANNER_AD_GROUP_ID='콘솔에서_발급한_리스트형_배너_ID'
npm run build
```

`test` 모드에 다른 ID를 넣거나 `live` 모드에 테스트 ID를 넣으면 빌드가 차단됩니다. 사업자 등록만으로 광고가 자동 삽입되지는 않습니다. 앱 코드는 모든 일반 화면을 상단 메뉴·독립 스크롤 본문·최하단 96px 광고 영역으로 분리하고, 토스 통합 SDK가 실제 광고 소재와 광고 네트워크를 선택해 표시합니다.

## 3. 콘솔에서 QR로 토스앱 테스트

1. 앱인토스 콘솔에서 해당 앱을 연 뒤, **앱 출시** 또는 **출시 관리** 화면으로 이동합니다.
2. `clearroute.ait`를 업로드합니다.
3. 업로드가 완료되면 **테스트하기**를 선택합니다.
4. 콘솔에 표시된 QR 코드를, 토스 앱에 로그인된 실제 휴대폰으로 스캔합니다.
5. 생성된 테스트용 앱 스킴으로 미니앱이 열립니다.

QR 테스트 조건은 아래와 같습니다.

| 조건              | 확인                              |
| ----------------- | --------------------------------- |
| 토스 앱 로그인    | 본인 계정으로 로그인              |
| 워크스페이스 멤버 | 콘솔의 해당 워크스페이스에 초대됨 |
| 사용자 연령       | 만 19세 이상                      |
| 토스 앱 버전      | 최신 버전 권장                    |

출시 전에는 일반 `intoss://` 스킴이 아니라 콘솔이 생성하는 **테스트용 QR/`intoss-private://` 스킴**으로만 테스트합니다. 번들을 업로드할 때마다 새로운 `deploymentId`가 발급됩니다.

## 4. 실기기 테스트 체크리스트

테스트를 한 번 이상 완료해야 검토 요청 버튼이 활성화됩니다. Android와 iOS에서 아래 항목을 확인합니다.

- [ ] 미니앱이 열리고 플랫폼 내비게이션·뒤로가기가 정상 작동한다.
- [ ] 지역·여행 조건·출발지 입력 후 코스 생성이 가능하다.
- [ ] 결과 없음·네트워크 오류·API 장애 안내가 사용자에게 이해하기 쉽다.
- [ ] 접근성 근거, 출처, 미확인 정보가 구분되어 보인다.
- [ ] 외부 지도 링크, 저장, 공유가 정상 작동한다.
- [ ] 첫 진입에 강제 바텀시트·전면 광고·권한 요청이 없다.
- [ ] 홈·알아보기·앱 정보·내 정보 화면에서 최하단 고정 배너가 1개만 표시되고 본문이 광고 뒤로 지나가지 않는다.
- [ ] 4개 화면 메뉴가 상단 한 줄에 고정되고, 메뉴를 누르면 선택한 화면의 처음으로 이동한다.
- [ ] 제보 모달이나 입력 키보드가 열리면 배너가 가려지거나 오클릭을 유도하지 않는다.
- [ ] 광고 클릭 후 돌아왔을 때 검색 결과와 뒤로가기가 정상 작동한다.
- [ ] 광고 미지원·No Fill·네트워크 실패 때 빈 광고 상자나 오류 문구가 남지 않는다.
- [ ] QR 테스트 번들은 `ait-ad-test-banner-id`, 출시 번들은 콘솔 운영 광고 그룹 ID를 사용한다.
- [ ] API CORS가 QR 테스트 도메인과 실제 서비스 도메인을 모두 허용한다.
- [ ] 실제 데이터 API가 HTTPS이며 비밀 키가 번들에 들어 있지 않다.
- [ ] 페이지 전환·스크롤·버튼 반응이 2초 이상 지연되지 않는다.

## 5. 검토 요청과 출시

1. `docs/RELEASE_CHECKLIST.md`의 항목을 모두 확인합니다.
2. 콘솔에서 **검토 요청하기**를 누릅니다. 테스트를 최소 한 번 완료해야 합니다.
3. 한 번에 하나의 버전만 검토 요청할 수 있습니다. 버그를 발견하면 요청을 취소하고, 수정·재빌드·재업로드 후 다시 요청합니다.
4. 승인되면 콘솔에서 **출시하기**를 선택합니다. 라이브 반영은 즉시 이루어질 수 있으므로, 출시 직전 실기기 테스트를 다시 합니다.
5. 출시 후에는 콘솔의 버전 관리에서 이전 버전으로 롤백할 수 있습니다.

## CI/CD는 선택 사항

GitHub 저장소와 CI/CD는 출시의 필수 조건이 아닙니다. 콘솔 QR 업로드만으로 충분합니다. 반복 배포가 필요해졌을 때만 콘솔의 **키** 메뉴에서 API 키를 발급하고 다음 명령을 검토하세요.

```powershell
npx ait token add
npx ait deploy -m "출시 메모"
```

API 키는 GitHub·코드·대화에 저장하지 말고 비밀 저장소 또는 로컬 자격증명에만 보관합니다.

## 공식 근거

- [미니앱 테스트하기](https://developers-apps-in-toss.toss.im/guide/operation/toss)
- [미니앱 출시하기](https://developers-apps-in-toss.toss.im/guide/operation/deploy)
- [미니앱 등록하기](https://developers-apps-in-toss.toss.im/guide/operation/console-workspace)
- [비게임 출시 가이드](https://developers-apps-in-toss.toss.im/checklist/app-nongame)
- [인앱 광고](https://developers-apps-in-toss.toss.im/ads/intro.html)
- [WebView 배너 광고](https://developers-apps-in-toss.toss.im/bedrock/reference/framework/%EA%B4%91%EA%B3%A0/BannerAd.html)
