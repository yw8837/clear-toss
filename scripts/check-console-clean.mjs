// 앱을 열었을 때 처리되지 않은 오류가 남지 않는지 확인한다.
// 사용자 식별키 발급이나 진입 경로 처리는 실패하더라도 앱을 멈추면 안 된다.
import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://127.0.0.1:5180/";
const paths = ["", "?screen=check", "?screen=report", "?screen=guide"];

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 900 },
});

const problems = [];

for (const suffix of paths) {
  const page = await context.newPage();

  page.on("pageerror", (error) => {
    problems.push(`${suffix || "/"} · 예외: ${error.message}`);
  });
  page.on("console", (msg) => {
    if (msg.type() !== "error") return;

    // 토스 앱 밖에서는 네이티브 SafeArea 값을 읽을 수 없어 TDS가 안내 로그를 남긴다.
    // 이는 SDK가 기본값 0으로 대체하는 정상 동작이므로 검증 대상에서 제외한다.
    if (msg.text().includes("SafeAreaInsets")) return;

    problems.push(`${suffix || "/"} · 콘솔 오류: ${msg.text()}`);
  });

  await page.goto(`${BASE}${suffix}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);

  const rendered = await page.locator(".cr-app").count();
  if (rendered === 0) {
    problems.push(`${suffix || "/"} · 화면이 그려지지 않았습니다.`);
  }

  await page.close();
}

await browser.close();

if (problems.length > 0) {
  for (const item of problems) console.log(`FAIL ${item}`);
  process.exit(1);
}
console.log("통과: 모든 진입 경로에서 오류 없이 화면이 열립니다.");
