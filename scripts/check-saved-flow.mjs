// 저장한 여행 열기와 삭제 동작을 실제 화면에서 확인하고 화면을 캡처한다.
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const BASE = process.env.AUDIT_URL ?? "http://localhost:5174/";
const OUT = process.env.SHOT_DIR ?? "/home/ubuntu/clearroute_shots";
mkdirSync(OUT, { recursive: true });

const savedFixture = [
  {
    id: "test-saved-1",
    createdAt: new Date().toISOString(),
    request: {
      region: "해운대",
      needs: "영유아",
      details: [],
      origin: "서울역",
      date: "20260828",
    },
    result: {
      지역: "해운대",
      추천_관광지: [
        {
          이름: "해운대해수욕장",
          주소: "부산 해운대구 우동",
          경사로: "있음",
          엘리베이터: "정보 없음",
          장애인화장실: "있음",
          장애인주차장: "있음",
        },
      ],
      이동지원: [],
      날씨: null,
    },
  },
];

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 900 },
  deviceScaleFactor: 2,
});
const page = await context.newPage();

await page.addInitScript((routes) => {
  window.localStorage.setItem(
    "clearroute.saved-routes.v1",
    JSON.stringify(routes),
  );
}, savedFixture);

// 삭제 확인은 TDS 모달로 받는다. 브라우저 기본 대화상자가 뜨면 즉시 실패로 본다.
let nativeDialogSeen = false;
page.on("dialog", (dialog) => {
  nativeDialogSeen = true;
  void dialog.dismiss();
});

await page.goto(BASE, { waitUntil: "networkidle" });
await page.getByRole("button", { name: "내 정보", exact: true }).click();
await page.waitForTimeout(300);
await page.screenshot({ path: `${OUT}/01_my_info.png`, fullPage: true });

const savedRow = page.locator(".saved-row").first();
if ((await savedRow.count()) === 0) {
  throw new Error("저장한 여행 항목을 찾지 못했습니다.");
}
await savedRow.click();
await page.waitForTimeout(400);
await page.screenshot({ path: `${OUT}/02_saved_detail.png`, fullPage: true });

const hasSearchHeading =
  (await page.getByRole("heading", { name: "어디 가시나요?" }).count()) > 0;
const hasResult = (await page.locator(".results").count()) > 0;
console.log(
  `저장 열기: 검색 폼 노출=${hasSearchHeading} · 결과 노출=${hasResult}`,
);

await page.getByRole("button", { name: "내 정보", exact: true }).click();
await page.waitForTimeout(300);
const before = await page.locator(".saved-item").count();
await page.locator(".saved-delete").first().click();
await page.waitForTimeout(400);

// TDS 확인 모달이 나타나는지 확인한 뒤 지우기를 누른다.
const confirmButton = page.getByRole("button", { name: "지우기" });
const modalShown = (await confirmButton.count()) > 0;
if (modalShown) {
  await page.screenshot({
    path: `${OUT}/03a_delete_modal.png`,
    fullPage: true,
  });
  await confirmButton.first().click();
  await page.waitForTimeout(400);
}
const after = await page.locator(".saved-item").count();
console.log(`삭제 확인: ${before}건 → ${after}건`);
await page.screenshot({ path: `${OUT}/03_after_delete.png`, fullPage: true });

await page.getByRole("button", { name: "알아보기", exact: true }).click();
await page.waitForTimeout(300);
await page.screenshot({ path: `${OUT}/04_check.png`, fullPage: true });

await browser.close();

if (hasSearchHeading || !hasResult) {
  console.log("실패: 저장한 여행을 열었을 때 결과만 보여야 합니다.");
  process.exit(1);
}
if (!modalShown) {
  console.log("실패: 삭제 확인 모달이 뜨지 않았습니다.");
  process.exit(1);
}
if (nativeDialogSeen) {
  console.log("실패: 브라우저 기본 확인창이 사용됐습니다.");
  process.exit(1);
}
if (after !== before - 1) {
  console.log("실패: 저장 삭제가 반영되지 않았습니다.");
  process.exit(1);
}
console.log(
  "통과: 저장 여행 바로 보기와 TDS 모달 기반 삭제가 정상 동작합니다.",
);
