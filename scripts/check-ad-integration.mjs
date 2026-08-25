import { existsSync, readFileSync } from "node:fs";

const read = (path) => readFileSync(path, "utf8");
const failures = [];
const expect = (condition, message) => {
  if (!condition) failures.push(message);
};

const componentPath = "src/components/AppBannerAd.tsx";
expect(existsSync(componentPath), "공통 하단 배너 컴포넌트가 필요합니다.");

if (existsSync(componentPath)) {
  const app = read("src/App.tsx");
  const component = read(componentPath);
  const platform = read("src/lib/platform.ts");
  const css = read("src/App.css");

  expect(
    (app.match(/<AppBannerAd\b/g) ?? []).length === 1,
    "공통 하단 배너는 App에 정확히 한 번 배치해야 합니다.",
  );
  expect(
    app.includes('<nav className="top-nav"') &&
      app.includes('["profile", "내 정보"]') &&
      !app.includes('className="bottom-nav"'),
    "4개 화면 메뉴는 상단에 고정하고 기존 하단 메뉴는 제거해야 합니다.",
  );
  expect(
    !component.includes("@apps-in-toss/web-framework"),
    "광고 컴포넌트가 SDK를 직접 import하면 안 됩니다.",
  );
  expect(
    /TossAds\??\.attachBanner/.test(platform),
    "플랫폼 어댑터가 attachBanner를 사용해야 합니다.",
  );
  expect(
    !app.includes("ait-ad-test-banner-id") &&
      !component.includes("ait-ad-test-banner-id"),
    "테스트 광고 ID를 화면 코드에 하드코딩하면 안 됩니다.",
  );
  expect(
    css.includes(".app-banner-ad.is-rendered") && css.includes("height: 96px"),
    "렌더 완료된 96px 고정 배너 스타일이 필요합니다.",
  );
  expect(
    css.includes(".app-page-content") && css.includes(".top-nav"),
    "본문 보호 영역과 상단 고정 메뉴 스타일이 필요합니다.",
  );
  expect(
    css.includes(".cr-app.has-banner-ad") &&
      !css.includes("body:has(.app-banner-ad.is-rendered)"),
    "광고 전용 영역은 CSS :has가 아닌 앱 상태로 확보해야 합니다.",
  );
}

if (failures.length) {
  failures.forEach((failure) => console.error(`FAIL ${failure}`));
  process.exit(1);
}
console.log("통과: 공통 하단 배너 광고의 경계와 단일 배치를 확인했습니다.");
