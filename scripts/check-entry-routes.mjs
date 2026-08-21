// 주요 기능 진입 경로가 알맞은 화면을 여는지 확인한다.
// 앱인토스 콘솔에는 intoss://clearroute/{경로} 형태로 등록하며,
// 웹에서는 같은 경로를 ?screen={경로}로 재현할 수 있다.
import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://127.0.0.1:5174/";

const cases = [
  {
    path: "check",
    label: "여행지 알아보기",
    expect: async (page) =>
      (await page.getByRole("heading", { name: "어디 가시나요?" }).count()) > 0,
  },
  {
    path: "report",
    label: "무장애 정보 제보하기",
    expect: async (page) => (await page.locator(".report-sheet").count()) > 0,
  },
  {
    path: "guide",
    label: "데이터 출처 보기",
    expect: async (page) =>
      (await page
        .getByRole("heading", { name: "데이터 출처와 운영 원칙" })
        .count()) > 0,
  },
];

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 900 },
});

let failed = 0;

for (const item of cases) {
  const page = await context.newPage();
  await page.goto(`${BASE}?screen=${item.path}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(600);

  const ok = await item.expect(page);
  console.log(`${ok ? "OK  " : "FAIL"} intoss://clearroute/${item.path} · ${item.label}`);
  if (!ok) failed += 1;

  await page.close();
}

await browser.close();

if (failed > 0) {
  console.log(`실패: ${failed}개 경로가 알맞은 화면을 열지 못했습니다.`);
  process.exit(1);
}
console.log("통과: 주요 기능 경로가 모두 해당 화면으로 바로 들어갑니다.");
