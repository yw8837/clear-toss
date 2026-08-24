import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://127.0.0.1:4173/";
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 900 },
});
const page = await context.newPage();

async function expectSingleVisibleBanner(label, { sameAs, differentFrom } = {}) {
  await page.waitForFunction(
    ({ sameAs: expected, differentFrom: previous }) => {
      const banner = document.querySelector(".app-banner-ad.is-rendered");
      const slot = banner?.querySelector("[data-ait-slot-id]");
      const slotId = slot?.getAttribute("data-ait-slot-id");
      if (!banner || !slotId || banner.getBoundingClientRect().height === 0) {
        return false;
      }
      if (expected && slotId !== expected) return false;
      if (previous && slotId === previous) return false;
      return true;
    },
    { sameAs, differentFrom },
    { timeout: 5_000 },
  );

  const banner = page.locator(".app-banner-ad.is-rendered");
  const slots = page.locator(".app-banner-ad [data-ait-slot-id]");
  if ((await slots.count()) !== 1) {
    throw new Error(`${label}: SDK 배너가 정확히 하나 렌더되지 않았습니다.`);
  }
  const box = await banner.boundingBox();
  const navBox = await page.locator(".bottom-nav").boundingBox();
  if (!box || !navBox || box.y + box.height > navBox.y) {
    throw new Error(`${label}: 광고가 하단 메뉴와 겹칩니다.`);
  }
  return await slots.getAttribute("data-ait-slot-id");
}

try {
  await page.goto(BASE, { waitUntil: "networkidle" });
  const persistentSlotId = await expectSingleVisibleBanner("홈");

  await page.getByRole("button", { name: "알아보기", exact: true }).click();
  await expectSingleVisibleBanner("알아보기", { sameAs: persistentSlotId });

  await page.getByRole("button", { name: "앱 정보", exact: true }).click();
  await expectSingleVisibleBanner("앱 정보", { sameAs: persistentSlotId });

  await page.getByRole("button", { name: "내 정보와 앱 설정 보기" }).click();
  await expectSingleVisibleBanner("내 정보", { sameAs: persistentSlotId });

  await page.getByRole("button", { name: "앱 정보", exact: true }).click();
  await page.getByRole("button", { name: "제보하기", exact: true }).click();
  await page.locator(".sheet-backdrop").waitFor({ state: "visible" });
  if (await page.locator(".app-banner-ad").isVisible()) {
    throw new Error("제보 모달 위에 광고가 노출됩니다.");
  }
  await page.getByRole("button", { name: "제보 닫기", exact: true }).click();
  const resumedSlotId = await expectSingleVisibleBanner("제보 모달 닫기 후", {
    differentFrom: persistentSlotId,
  });

  await page.evaluate(() => {
    window.__ait.patch("ads", { forceNoFill: true });
  });
  await page.getByRole("button", { name: "제보하기", exact: true }).click();
  await page.getByRole("button", { name: "제보 닫기", exact: true }).click();
  await page.waitForFunction(
    (previous) => {
      const banner = document.querySelector(".app-banner-ad");
      const slot = banner?.querySelector("[data-ait-slot-id]");
      return (
        banner?.getBoundingClientRect().height === 0 &&
        slot?.getAttribute("data-ait-slot-id") !== previous
      );
    },
    resumedSlotId,
    { timeout: 5_000 },
  );

  console.log(
    "통과: 모든 일반 화면의 영속 고정 배너·단일 슬롯·모달 보호·No Fill 접힘을 확인했습니다.",
  );
} finally {
  await browser.close();
}
