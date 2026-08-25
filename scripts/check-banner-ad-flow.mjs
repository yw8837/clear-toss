import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://127.0.0.1:4173/";
const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 390, height: 900 },
});
const page = await context.newPage();

async function expectSingleVisibleBanner(
  label,
  { sameAs, differentFrom } = {},
) {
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
  if (!(await page.locator(".cr-app.has-banner-ad").count())) {
    throw new Error(
      `${label}: 앱 셸이 광고 전용 96px 영역을 확보하지 않았습니다.`,
    );
  }
  if ((await slots.count()) !== 1) {
    throw new Error(`${label}: SDK 배너가 정확히 하나 렌더되지 않았습니다.`);
  }
  const box = await banner.boundingBox();
  const viewport = page.viewportSize();
  if (!box || !viewport || Math.abs(box.y + box.height - viewport.height) > 1) {
    throw new Error(`${label}: 광고가 화면 최하단에 고정되지 않았습니다.`);
  }

  const contentViewport = page.locator(".app-page-content");
  const initialContentBox = await contentViewport.boundingBox();
  if (
    !initialContentBox ||
    !box ||
    initialContentBox.y + initialContentBox.height > box.y + 1
  ) {
    throw new Error(
      `${label}: 스크롤 본문 영역이 고정 광고 뒤까지 이어집니다.`,
    );
  }

  const bodyScrolls = await page.evaluate(
    () => document.documentElement.scrollHeight > window.innerHeight + 1,
  );
  if (bodyScrolls) {
    throw new Error(`${label}: 본문 대신 전체 문서가 스크롤됩니다.`);
  }

  await contentViewport.evaluate((content) => {
    content.scrollTop = content.scrollHeight;
  });
  await page.waitForTimeout(80);
  const contentBox = await contentViewport.boundingBox();
  const scrolledBannerBox = await banner.boundingBox();
  const lastContentBox = await contentViewport
    .locator(":scope > :last-child")
    .boundingBox();
  if (
    !contentBox ||
    !scrolledBannerBox ||
    !lastContentBox ||
    contentBox.y + contentBox.height > scrolledBannerBox.y + 1 ||
    lastContentBox.y + lastContentBox.height >
      contentBox.y + contentBox.height - 16
  ) {
    throw new Error(`${label}: 마지막 본문이 고정 광고에 가립니다.`);
  }
  return await slots.getAttribute("data-ait-slot-id");
}

async function expectStickyTopNavigation(label) {
  const nav = page.locator(".top-nav");
  if ((await nav.count()) !== 1) {
    throw new Error(`${label}: 상단 메뉴가 정확히 하나 필요합니다.`);
  }
  if ((await page.locator(".bottom-nav").count()) !== 0) {
    throw new Error(`${label}: 기존 하단 메뉴가 남아 있습니다.`);
  }

  const labels = await nav.getByRole("button").allTextContents();
  const expected = ["홈", "알아보기", "앱 정보", "내 정보"];
  if (JSON.stringify(labels) !== JSON.stringify(expected)) {
    throw new Error(
      `${label}: 상단 메뉴는 홈·알아보기·앱 정보·내 정보 순서여야 합니다.`,
    );
  }

  const buttonBoxes = await nav.getByRole("button").evaluateAll((buttons) =>
    buttons.map((button) => {
      const box = button.getBoundingClientRect();
      return { width: box.width, height: box.height };
    }),
  );
  if (buttonBoxes.some(({ width, height }) => width < 44 || height < 44)) {
    throw new Error(`${label}: 상단 메뉴 터치 영역이 44×44px보다 작습니다.`);
  }

  await page.locator(".app-page-content").evaluate((content) => {
    content.scrollTop = content.scrollHeight;
  });
  await page.waitForTimeout(80);
  const navBox = await nav.boundingBox();
  const navPosition = await nav.evaluate(
    (element) => getComputedStyle(element).position,
  );
  if (
    !navBox ||
    Math.abs(navBox.y) > 1 ||
    navBox.height > 72 ||
    navPosition !== "sticky"
  ) {
    throw new Error(
      `${label}: 상단 메뉴가 72px 이하 높이로 화면 위에 고정되지 않았습니다.`,
    );
  }
}

async function expectCleanPointerFocus(label) {
  const outlineStyle = await page
    .locator(".top-nav button.active")
    .evaluate((button) => getComputedStyle(button).outlineStyle);
  if (outlineStyle !== "none") {
    throw new Error(
      `${label}: 탭한 메뉴에 브라우저 기본 검은 외곽선이 남습니다.`,
    );
  }
}

async function expectTabStartsAtTop(label) {
  const position = await page
    .locator(".app-page-content")
    .evaluate((content) => content.scrollTop);
  const navBox = await page.locator(".top-nav").boundingBox();
  const contentBox = await page.locator(".app-page-content").boundingBox();
  if (
    position > 1 ||
    !navBox ||
    !contentBox ||
    contentBox.y < navBox.y + navBox.height
  ) {
    throw new Error(
      `${label}: 메뉴 이동 뒤 새 화면의 처음으로 이동하지 않았습니다.`,
    );
  }
}

async function expectKeyboardHidesBanner() {
  const input = page.locator("#region-input");
  await input.focus();
  await page.waitForFunction(() =>
    document.querySelector(".cr-app")?.classList.contains("is-input-focused"),
  );

  const state = await page.locator(".cr-app").evaluate((app) => ({
    reservesBanner: app.classList.contains("has-banner-ad"),
    paddingBottom: Number.parseFloat(getComputedStyle(app).paddingBottom),
  }));
  if (
    state.reservesBanner ||
    state.paddingBottom >= 96 ||
    (await page.locator(".app-banner-ad").isVisible())
  ) {
    throw new Error(
      "입력 키보드가 열렸을 때 광고와 96px 예약 영역이 남습니다.",
    );
  }

  await input.blur();
  await page.waitForFunction(() =>
    document.querySelector(".cr-app")?.classList.contains("has-banner-ad"),
  );
}

try {
  await page.goto(BASE, { waitUntil: "networkidle" });
  await expectStickyTopNavigation("홈");
  const persistentSlotId = await expectSingleVisibleBanner("홈");

  await page.getByRole("button", { name: "알아보기", exact: true }).click();
  await expectStickyTopNavigation("알아보기");
  await expectSingleVisibleBanner("알아보기", { sameAs: persistentSlotId });
  await expectKeyboardHidesBanner();

  await page.getByRole("button", { name: "앱 정보", exact: true }).click();
  await expectStickyTopNavigation("앱 정보");
  await expectSingleVisibleBanner("앱 정보", { sameAs: persistentSlotId });

  await page.getByRole("button", { name: "내 정보", exact: true }).click();
  await expectCleanPointerFocus("내 정보");
  await expectTabStartsAtTop("내 정보");
  await expectStickyTopNavigation("내 정보");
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
        !document
          .querySelector(".cr-app")
          ?.classList.contains("has-banner-ad") &&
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
