import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://localhost:5174/";
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 900 },
});
const page = await context.newPage();

await page.addInitScript(() => {
  if (window.sessionStorage.getItem("clearroute-integrated-test") === "ready")
    return;
  window.localStorage.clear();
  window.localStorage.setItem("clearroute.map-usage.v1", "2");
  window.sessionStorage.setItem("clearroute-integrated-test", "ready");
});

await page.goto(new URL("/check", BASE).toString(), {
  waitUntil: "networkidle",
});
const regionInput = page.locator("#region-input");
await regionInput.click();
await regionInput.pressSequentially("서울로7017");
const submitButton = page.locator("button.main-cta");
await page.waitForFunction(
  (button) => button instanceof HTMLButtonElement && !button.disabled,
  await submitButton.elementHandle(),
);
await page.locator("form").evaluate((form) => {
  if (form instanceof HTMLFormElement) form.requestSubmit();
});
await page.waitForTimeout(1200);
if ((await page.locator(".results").count()) !== 1) {
  const diagnostic = (await page.locator("body").innerText()).slice(0, 1200);
  throw new Error(`검색 결과가 열리지 않았습니다. 화면 내용: ${diagnostic}`);
}

const shareButton = page.getByRole("button", { name: "공유", exact: true });
if ((await shareButton.count()) !== 1 || (await shareButton.isDisabled())) {
  throw new Error("비로그인 공유 버튼이 유지되지 않았습니다.");
}

await page.getByRole("button", { name: "지도 보기", exact: true }).click();
const mapModal = page.getByRole("heading", { name: "지도를 계속 볼까요?" });
try {
  await mapModal.waitFor({ state: "visible", timeout: 5000 });
} catch {
  const count = await page.evaluate(() =>
    window.localStorage.getItem("clearroute.map-usage.v1"),
  );
  throw new Error(
    `지도 3회째 토스 계정 연결 안내가 뜨지 않았습니다. 현재 횟수=${count}`,
  );
}
await page.getByRole("button", { name: "다음에" }).click();

await page.getByRole("button", { name: "이 장소 저장" }).click();
const saveModal = page.getByRole("heading", { name: "여행을 저장할까요?" });
await saveModal.waitFor({ state: "visible", timeout: 5000 });
await page.getByRole("button", { name: "연결하기" }).click();
await page.getByRole("heading", { name: "변경되면 알려드릴까요?" }).waitFor();
await page.getByRole("button", { name: "지금은 안 받기" }).click();
await page.getByRole("button", { name: "저장됨" }).waitFor();

await page.getByRole("button", { name: "내 정보", exact: true }).click();
await page.getByText("연결됨", { exact: true }).waitFor();
if ((await page.locator(".saved-item").count()) !== 1) {
  throw new Error("계정 연결 후 저장한 여행이 내 정보에 표시되지 않았습니다.");
}

const naverButton = page.getByRole("radio", { name: "네이버지도" });
await naverButton.click();
if ((await naverButton.getAttribute("aria-checked")) !== "true") {
  throw new Error("네이버지도 설정이 즉시 반영되지 않았습니다.");
}
await page.reload({ waitUntil: "networkidle" });
await page.getByRole("button", { name: "내 정보", exact: true }).click();
const persistedNaver = page.getByRole("radio", { name: "네이버지도" });
if ((await persistedNaver.getAttribute("aria-checked")) !== "true") {
  throw new Error("지도 앱 설정이 재실행 후 유지되지 않았습니다.");
}

await page.getByRole("button", { name: "이 기기에서 연결 해제" }).click();
await page
  .getByRole("heading", { name: "이 기기에서 연결을 해제할까요?" })
  .waitFor();
await page.getByRole("button", { name: "연결 해제" }).click();
await page.reload({ waitUntil: "networkidle" });
await page.getByRole("button", { name: "내 정보", exact: true }).click();
if ((await page.getByText("연결 전", { exact: true }).count()) !== 1) {
  throw new Error("계정 연결 해제 상태가 재실행 후 유지되지 않았습니다.");
}
if ((await page.locator(".saved-item").count()) !== 0) {
  throw new Error("계정 연결 해제 뒤 저장 캐시가 기기에 남아 있습니다.");
}

console.log(
  "통과: 공유 비로그인, 지도 3회 제한, 저장 로그인, 저장 목록, 지도 설정 영속성, 연결 해제 캐시 정리가 정상입니다.",
);
await browser.close();
