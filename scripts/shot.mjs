// 조건 칩·헤더 레이아웃과 텍스트 겹침을 실제 화면에서 확인한다.
import { chromium } from "playwright";
import fs from "node:fs";

const OUT = process.argv[2] || "C:/Users/최용우/Desktop/Toss/클리어루트/shots";
const BASE = process.env.AUDIT_URL || "http://127.0.0.1:5175/";
fs.mkdirSync(OUT, { recursive: true });

const overlapCheck = () => {
  const rects = [];
  const nodes = document.querySelectorAll(
    ".search-panel button, .search-panel legend, .chip, .filter-hint",
  );
  for (const node of nodes) {
    if (!(node instanceof HTMLElement)) continue;
    if (node.children.length > 0 && !node.classList.contains("chip")) continue;
    const r = node.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    rects.push({ t: (node.innerText || "").trim().slice(0, 22), r });
  }
  const issues = [];
  for (let i = 0; i < rects.length; i++) {
    for (let j = i + 1; j < rects.length; j++) {
      const a = rects[i].r;
      const b = rects[j].r;
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > 2 && oy > 2) {
        issues.push(
          `${rects[i].t} <-> ${rects[j].t} (${Math.round(ox)}x${Math.round(oy)})`,
        );
      }
    }
  }
  const clipped = [];
  document.querySelectorAll("body *").forEach((node) => {
    if (!(node instanceof HTMLElement)) return;
    if (node.scrollWidth - node.clientWidth > 2 && node.clientWidth > 0) {
      const style = getComputedStyle(node);
      if (style.overflowX === "hidden" || style.overflowX === "visible") {
        clipped.push(
          `${node.className || node.tagName}: ${node.scrollWidth}>${node.clientWidth}`,
        );
      }
    }
  });
  return {
    issues: [...new Set(issues)].slice(0, 20),
    clipped: [...new Set(clipped)].slice(0, 10),
  };
};

for (const [name, width, height] of [
  ["360", 360, 780],
  ["390", 390, 844],
  ["430", 430, 932],
]) {
  const browser = await chromium.launch();
  const page = await browser.newPage({
    viewport: { width, height },
    deviceScaleFactor: 2,
  });
  await page.goto(BASE, { waitUntil: "networkidle" });
  await page.screenshot({ path: `${OUT}/home_${name}.png`, fullPage: true });
  console.log(
    `home_${name}`,
    JSON.stringify(await page.evaluate(overlapCheck), null, 0),
  );

  await page
    .getByRole("button", { name: "가기 전에 알아보기" })
    .first()
    .click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${OUT}/check_${name}.png`, fullPage: true });
  console.log(
    `check_${name}`,
    JSON.stringify(await page.evaluate(overlapCheck), null, 0),
  );

  await page.getByRole("button", { name: "직접 고르기" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/detail_${name}.png`, fullPage: true });
  console.log(
    `detail_${name}`,
    JSON.stringify(await page.evaluate(overlapCheck), null, 0),
  );

  await page.getByRole("button", { name: "내 정보", exact: true }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/profile_${name}.png`, fullPage: true });
  console.log(
    `profile_${name}`,
    JSON.stringify(await page.evaluate(overlapCheck), null, 0),
  );
  await page.locator(".app-page-content").evaluate((content) => {
    content.scrollTop = content.scrollHeight;
  });
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${OUT}/profile_bottom_${name}.png` });

  await browser.close();
}
console.log("done");
