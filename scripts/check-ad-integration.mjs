import { readFileSync } from "node:fs";

const read = (path) => readFileSync(path, "utf8");
const app = read("src/App.tsx");
const component = read("src/components/ResultBannerAd.tsx");
const platform = read("src/lib/platform.ts");
const css = read("src/App.css");

const failures = [];
const expect = (condition, message) => {
  if (!condition) failures.push(message);
};

expect(
  (app.match(/<ResultBannerAd\b/g) ?? []).length === 1,
  "결과 배너는 App에 정확히 한 번 배치해야 합니다.",
);
expect(
  app.indexOf("<ResultBannerAd") > app.indexOf('className="disclaimer"'),
  "결과 배너는 안내·제보 문구 뒤에 있어야 합니다.",
);
expect(
  !component.includes("@apps-in-toss/web-framework"),
  "광고 컴포넌트가 SDK를 직접 import하면 안 됩니다.",
);
expect(
  platform.includes("TossAds.attachBanner"),
  "플랫폼 어댑터가 attachBanner를 사용해야 합니다.",
);
expect(
  !app.includes("ait-ad-test-banner-id"),
  "테스트 광고 ID를 화면 코드에 하드코딩하면 안 됩니다.",
);
expect(
  css.includes(".result-banner-ad.is-rendered"),
  "렌더 완료 광고 스타일이 필요합니다.",
);

if (failures.length) {
  failures.forEach((failure) => console.error(`FAIL ${failure}`));
  process.exit(1);
}
console.log("통과: 결과 배너 광고의 경계와 단일 배치를 확인했습니다.");
