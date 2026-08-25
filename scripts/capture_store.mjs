// 앱인토스 콘솔 세로형 규격(636x1048)에 맞춰 실제 앱 화면을 촬영한다.
// PowerShell 경유 시 한글 인자 인코딩이 깨질 수 있어 구조 기반 선택자를 쓴다.
import { chromium } from "playwright";
import fs from "node:fs";

const OUT = process.argv[2];
const BASE = process.argv[3] || "http://localhost:5180/";
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const ctx = await browser.newContext({
  viewport: { width: 636, height: 1048 },
  deviceScaleFactor: 1,
});
const page = await ctx.newPage();
page.setDefaultTimeout(180000);

async function shot(name) {
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${OUT}/${name}.png` });
  console.log("shot", name);
}

async function scrollToSelector(selector, offset = 0) {
  await page.evaluate(
    ([sel, off]) => {
      const el = document.querySelector(sel);
      const scrollArea = document.querySelector(".app-page-content");
      if (el && scrollArea) {
        const top =
          el.getBoundingClientRect().top -
          scrollArea.getBoundingClientRect().top +
          scrollArea.scrollTop +
          off;
        scrollArea.scrollTo(0, Math.max(0, top));
      }
    },
    [selector, offset],
  );
  await page.waitForTimeout(500);
}

await page.goto(BASE, { waitUntil: "networkidle" });
await shot("01_home");

await page.locator(".main-cta").first().click();
await page.waitForSelector(".search-panel");
await page.waitForTimeout(400);
await page.locator(".filter-legend-row .text-link").click();
await page.waitForTimeout(300);
await page.locator(".search-panel input").first().fill("국립중앙박물관");
await page.locator('[role="radio"]').nth(2).click();
await page.waitForTimeout(200);
const detailChips = page.locator(".filter-block").nth(1).locator(".chip");
await detailChips.nth(0).click();
await detailChips.nth(1).click();
await page.waitForTimeout(300);
await shot("02_input");

await page.locator(".search-panel form .main-cta").first().click();
await page.waitForSelector(".results", { timeout: 180000 });
await page.waitForTimeout(1500);

// 결과 상단이 화면 맨 위에 오도록 스크롤
await scrollToSelector(".results", -16);
await shot("03_result");

// 장소 목록
await scrollToSelector(".place-list", -16);
await shot("04_places");

// 이동지원 카드
const transport = await page
  .locator(".transport-card, .results .support-card, .results .info-card")
  .count();
if (transport) {
  await scrollToSelector(
    ".transport-card, .results .support-card, .results .info-card",
    -16,
  );
} else {
  await scrollToSelector(".result-actions", -560);
}
await shot("05_transport");

// 제보 시트: 결과 하단의 '제보해 주세요' 링크 버튼
const reportBtn = page
  .locator(".results .text-link, .coverage-notice button")
  .last();
if (await reportBtn.count()) {
  await reportBtn.scrollIntoViewIfNeeded();
  await reportBtn.click();
  await page.waitForSelector('.sheet, .report-sheet, [role="dialog"]', {
    timeout: 15000,
  });
  await page.waitForTimeout(900);
  await shot("06_report");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(500);
}

// 정보 탭
await page.getByRole("button", { name: "앱 정보", exact: true }).click();
await page.waitForTimeout(900);
await page.locator(".app-page-content").evaluate((content) => {
  content.scrollTop = 0;
});
await shot("07_datasource");

await browser.close();
console.log("done");
