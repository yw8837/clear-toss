import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://127.0.0.1:4173/";
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 900 },
});
const page = await context.newPage();

try {
  const runSearch = async ({ forceNoFill = false } = {}) => {
    await page.goto(new URL("/check", BASE).toString(), {
      waitUntil: "networkidle",
    });
    if (forceNoFill) {
      await page.evaluate(() => {
        window.__ait.patch("ads", { forceNoFill: true });
      });
    }
    await page.locator("#region-input").fill("서울로7017");
    await page.locator("form").evaluate((form) => {
      if (form instanceof HTMLFormElement) form.requestSubmit();
    });
    await page.locator(".results").waitFor({
      state: "visible",
      timeout: 30_000,
    });
  };

  await page.goto(BASE, { waitUntil: "networkidle" });
  if ((await page.locator(".result-banner-ad").count()) !== 0) {
    throw new Error("첫 화면에 광고 영역이 생겼습니다.");
  }

  await runSearch();
  await page
    .locator(".result-banner-ad.is-rendered")
    .waitFor({ state: "visible", timeout: 5_000 });
  if (
    (await page.locator(".result-banner-ad [data-ait-slot-id]").count()) !== 1
  ) {
    throw new Error("검색 결과에 단일 SDK 배너가 렌더되지 않았습니다.");
  }

  const orderIsCorrect = await page.evaluate(() => {
    const disclaimer = document.querySelector(".disclaimer");
    const ad = document.querySelector(".result-banner-ad");
    return Boolean(
      disclaimer &&
        ad &&
        (disclaimer.compareDocumentPosition(ad) &
          Node.DOCUMENT_POSITION_FOLLOWING),
    );
  });
  if (!orderIsCorrect) {
    throw new Error("광고가 결과 안내·제보 문구보다 앞에 배치됐습니다.");
  }

  await runSearch({ forceNoFill: true });
  await page.waitForTimeout(300);
  const failedBox = page.locator(".result-banner-ad");
  if (
    (await failedBox.count()) !== 1 ||
    (await failedBox.evaluate(
      (element) => element.getBoundingClientRect().height,
    )) !== 0
  ) {
    throw new Error("No Fill 광고 영역이 완전히 접히지 않았습니다.");
  }

  console.log("통과: 결과 배너 성공·No Fill·단일 배치를 확인했습니다.");
} finally {
  await browser.close();
}
