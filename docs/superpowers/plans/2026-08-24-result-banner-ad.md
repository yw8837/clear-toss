# Result Banner Ad Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add one policy-compliant Apps in Toss WebView banner at the end of a successful ClearRoute search result without changing any core search, accessibility, save, share, map, or report behavior.

**Architecture:** Keep all `@apps-in-toss/web-framework` advertising calls in `src/lib/platform.ts`, expose one failure-safe `attachResultBannerAd` adapter, and let a focused React component own mount/unmount state. The result screen renders that component once after the existing disclaimer; environment mode validation prevents test and live advertising IDs from being mixed.

**Tech Stack:** React 18, TypeScript 5.7, Vite 6, `@apps-in-toss/web-framework` 3.0.3, `@apps-in-toss/devtools` 3.0.3, Playwright 1.49, Node.js release checks

**Spec:** `docs/superpowers/specs/2026-08-24-result-banner-ad-design.md`

## Global Constraints

- Use only the WebView list banner format through `TossAds.attachBanner`; do not add interstitial or rewarded advertising.
- Show exactly one banner only after a successful search result's existing place, stay, support, save, share, disclaimer, and report content.
- Do not show advertising on first entry, search input, loading, error, or no-result states.
- Keep all advertising SDK calls inside `src/lib/platform.ts`; UI components must not import `@apps-in-toss/web-framework` directly.
- Use `ait-ad-test-banner-id` only in test mode and a console-issued list banner `adGroupId` only in live mode.
- Collapse the entire ad area before render and after unsupported, initialization-failed, no-fill, or render-failed outcomes.
- Do not alter SDK-rendered Ad labeling, copy, CTA, color, typography, or dimensions outside official `attachBanner` options.
- Do not retry or automatically refresh failed ads.
- Do not modify `backend/legacy/`, the separate MCP source, backend recommendation logic, or existing public API behavior.

## File Map

- Create `src/components/ResultBannerAd.tsx`: React lifecycle and rendered/failed visibility only.
- Modify `src/lib/platform.ts`: initialize, attach, callbacks, cleanup, and unsupported/error handling for Toss Ads.
- Modify `src/App.tsx`: render one result banner after the result disclaimer.
- Modify `src/App.css`: collapsed pre-render state, 100% target width, and separated rendered state.
- Create `scripts/check-banner-ad-flow.mjs`: Playwright behavior test using Apps in Toss devtools success and no-fill modes.
- Create `scripts/check-ad-integration.mjs`: source-boundary and single-placement regression check.
- Modify `scripts/verify-release-env.mjs`: validate `off`, `test`, and `live` advertising build modes.
- Modify `.env.example`: document ad mode and ID pairs.
- Modify `README.md`, `AGENTS.md`, `docs/APPS_IN_TOSS_TEST_GUIDE.md`, `docs/RELEASE_CHECKLIST.md`, `docs/앱인토스_콘솔_규정.md`, `docs/조건선택_개선_및_검증.md`, and `docs/최종_완료_보고.md`: record current banner support and test/live release steps.

---

### Task 1: Advertising Environment Contract and Failing Integration Checks

**Files:**
- Create: `scripts/check-ad-integration.mjs`
- Modify: `scripts/verify-release-env.mjs`
- Modify: `.env.example`
- Modify: `package.json`

**Interfaces:**
- Consumes: existing `.env.local` and process environment loading rules in `scripts/verify-release-env.mjs`
- Produces: `VITE_TOSS_BANNER_AD_MODE` with `off | test | live`, `VITE_TOSS_BANNER_AD_GROUP_ID`, and `npm run check:ads`

- [ ] **Step 1: Write the failing source integration check**

Create `scripts/check-ad-integration.mjs` with assertions that require the final file boundaries and one result placement:

```js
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

expect((app.match(/<ResultBannerAd\b/g) ?? []).length === 1, "결과 배너는 App에 정확히 한 번 배치해야 합니다.");
expect(app.indexOf("<ResultBannerAd") > app.indexOf('className="disclaimer"'), "결과 배너는 안내·제보 문구 뒤에 있어야 합니다.");
expect(!component.includes("@apps-in-toss/web-framework"), "광고 컴포넌트가 SDK를 직접 import하면 안 됩니다.");
expect(platform.includes("TossAds.attachBanner"), "플랫폼 어댑터가 attachBanner를 사용해야 합니다.");
expect(!read("src/App.tsx").includes("ait-ad-test-banner-id"), "테스트 광고 ID를 화면 코드에 하드코딩하면 안 됩니다.");
expect(css.includes(".result-banner-ad.is-rendered"), "렌더 완료 광고 스타일이 필요합니다.");

if (failures.length) {
  failures.forEach((failure) => console.error(`FAIL ${failure}`));
  process.exit(1);
}
console.log("통과: 결과 배너 광고의 경계와 단일 배치를 확인했습니다.");
```

- [ ] **Step 2: Run the check and confirm the intended failure**

Run: `node scripts/check-ad-integration.mjs`

Expected: FAIL because `src/components/ResultBannerAd.tsx` does not exist yet.

- [ ] **Step 3: Add exact test/live/off environment validation**

Extend `scripts/verify-release-env.mjs` after the HTTPS checks:

```js
const testBannerId = "ait-ad-test-banner-id";
const adMode = (process.env.VITE_TOSS_BANNER_AD_MODE ?? localEnv.VITE_TOSS_BANNER_AD_MODE ?? "off").trim();
const bannerAdGroupId = (process.env.VITE_TOSS_BANNER_AD_GROUP_ID ?? localEnv.VITE_TOSS_BANNER_AD_GROUP_ID ?? "").trim();

if (!["off", "test", "live"].includes(adMode)) {
  console.error("Release build blocked: VITE_TOSS_BANNER_AD_MODE must be off, test, or live.");
  process.exit(1);
}
if (adMode === "off" && bannerAdGroupId) {
  console.error("Release build blocked: remove VITE_TOSS_BANNER_AD_GROUP_ID when ad mode is off.");
  process.exit(1);
}
if (adMode === "test" && bannerAdGroupId !== testBannerId) {
  console.error(`Release build blocked: test mode must use ${testBannerId}.`);
  process.exit(1);
}
if (adMode === "live" && (!bannerAdGroupId || bannerAdGroupId === testBannerId)) {
  console.error("Release build blocked: live mode requires a console-issued banner ad group ID.");
  process.exit(1);
}
```

Add to `.env.example`:

```dotenv
# off: 광고 없이 실행, test: 공식 테스트 광고, live: 콘솔 운영 광고
VITE_TOSS_BANNER_AD_MODE=off
# test에서는 ait-ad-test-banner-id, live에서는 콘솔의 리스트형 배너 광고 그룹 ID
VITE_TOSS_BANNER_AD_GROUP_ID=
```

Add to `package.json` scripts:

```json
"check:ads": "node scripts/check-ad-integration.mjs"
```

- [ ] **Step 4: Exercise all environment branches**

Run these PowerShell commands independently:

```powershell
$env:VITE_API_BASE_URL='https://clearroute-api-production.up.railway.app'
$env:VITE_TOSS_BANNER_AD_MODE='test'
$env:VITE_TOSS_BANNER_AD_GROUP_ID='wrong-id'
node scripts/verify-release-env.mjs
```

Expected: FAIL with `test mode must use ait-ad-test-banner-id`.

```powershell
$env:VITE_TOSS_BANNER_AD_MODE='live'
$env:VITE_TOSS_BANNER_AD_GROUP_ID='ait-ad-test-banner-id'
node scripts/verify-release-env.mjs
```

Expected: FAIL with `live mode requires a console-issued banner ad group ID`.

```powershell
$env:VITE_TOSS_BANNER_AD_MODE='test'
$env:VITE_TOSS_BANNER_AD_GROUP_ID='ait-ad-test-banner-id'
node scripts/verify-release-env.mjs
```

Expected: PASS.

- [ ] **Step 5: Commit the environment contract and red integration check**

```powershell
git add -- .env.example package.json scripts/verify-release-env.mjs scripts/check-ad-integration.mjs
git commit -m "test: define banner ad release contract"
```

### Task 2: Failure-Safe Toss Ads Platform Adapter

**Files:**
- Modify: `src/lib/platform.ts`

**Interfaces:**
- Consumes: dynamically loaded `AppsInTossModule`, `TossAds.initialize`, and `TossAds.attachBanner`
- Produces: `attachResultBannerAd(target: HTMLElement, adGroupId: string, callbacks: ResultBannerAdCallbacks): Promise<ResultBannerAdHandle | null>`

- [ ] **Step 1: Add public adapter types and a single initialization promise**

Add near the platform module loader:

```ts
export type ResultBannerAdCallbacks = {
  onRendered: () => void;
  onFailed: () => void;
};

export type ResultBannerAdHandle = {
  destroy: () => void;
};

let tossAdsInitialization: Promise<boolean> | null = null;
```

- [ ] **Step 2: Implement initialization with support checks and a bounded wait**

Add a private helper that resolves once, never throws, and does not retry:

```ts
async function initializeTossAds(sdk: AppsInTossModule): Promise<boolean> {
  if (tossAdsInitialization !== null) return tossAdsInitialization;
  tossAdsInitialization = new Promise<boolean>((resolve) => {
    const initialize = sdk.TossAds?.initialize;
    if (
      typeof initialize !== "function" ||
      (typeof initialize.isSupported === "function" && !initialize.isSupported())
    ) {
      resolve(false);
      return;
    }

    let settled = false;
    const finish = (result: boolean) => {
      if (settled) return;
      settled = true;
      window.clearTimeout(timeout);
      resolve(result);
    };
    const timeout = window.setTimeout(() => finish(false), 5_000);

    try {
      initialize({
        callbacks: {
          onInitialized: () => finish(true),
          onInitializationFailed: () => finish(false),
        },
      });
    } catch {
      finish(false);
    }
  });
  return tossAdsInitialization;
}
```

- [ ] **Step 3: Implement attach and cleanup without leaking errors**

Add the exported adapter:

```ts
export async function attachResultBannerAd(
  target: HTMLElement,
  adGroupId: string,
  callbacks: ResultBannerAdCallbacks,
): Promise<ResultBannerAdHandle | null> {
  const sdk = await loadSdk();
  if (!sdk || !adGroupId.trim()) return null;

  const attachBanner = sdk.TossAds?.attachBanner;
  if (
    typeof attachBanner !== "function" ||
    (typeof attachBanner.isSupported === "function" && !attachBanner.isSupported()) ||
    !(await initializeTossAds(sdk))
  ) {
    callbacks.onFailed();
    return null;
  }

  try {
    return attachBanner(adGroupId, target, {
      theme: "auto",
      tone: "grey",
      variant: "expanded",
      callbacks: {
        onAdRendered: callbacks.onRendered,
        onAdFailedToRender: callbacks.onFailed,
        onNoFill: callbacks.onFailed,
      },
    });
  } catch {
    callbacks.onFailed();
    return null;
  }
}
```

- [ ] **Step 4: Run TypeScript and lint checks**

Run: `npm run typecheck && npm run lint`

Expected: PASS with no SDK type errors or unused declarations.

- [ ] **Step 5: Commit the platform adapter**

```powershell
git add -- src/lib/platform.ts
git commit -m "feat: add Toss banner ad platform adapter"
```

### Task 3: Result Banner Component, Placement, and Browser Behavior Test

**Files:**
- Create: `src/components/ResultBannerAd.tsx`
- Create: `scripts/check-banner-ad-flow.mjs`
- Modify: `src/App.tsx`
- Modify: `src/App.css`
- Modify: `package.json`

**Interfaces:**
- Consumes: `attachResultBannerAd` and `VITE_TOSS_BANNER_AD_GROUP_ID`
- Produces: `ResultBannerAd` component with `.result-banner-ad`, `.result-banner-ad__target`, and `.is-rendered` state classes

- [ ] **Step 1: Write the failing browser flow check**

Create `scripts/check-banner-ad-flow.mjs` that uses the existing search form and devtools mock:

```js
import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://127.0.0.1:4173/";
const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 390, height: 900 } });
const page = await context.newPage();

const runSearch = async ({ forceNoFill = false } = {}) => {
  await page.goto(new URL("/check", BASE).toString(), { waitUntil: "networkidle" });
  if (forceNoFill) {
    await page.evaluate(() => window.__ait.patch("ads", { forceNoFill: true }));
  }
  await page.locator("#region-input").fill("서울로7017");
  await page.locator("form").evaluate((form) => {
    if (form instanceof HTMLFormElement) form.requestSubmit();
  });
  await page.locator(".results").waitFor({ state: "visible", timeout: 30_000 });
};

await page.goto(BASE, { waitUntil: "networkidle" });
if ((await page.locator(".result-banner-ad").count()) !== 0) {
  throw new Error("첫 화면에 광고 영역이 생겼습니다.");
}

await runSearch();
await page.locator(".result-banner-ad.is-rendered").waitFor({ state: "visible" });
if ((await page.locator(".result-banner-ad [data-ait-slot-id]").count()) !== 1) {
  throw new Error("검색 결과에 단일 SDK 배너가 렌더되지 않았습니다.");
}
const orderIsCorrect = await page.evaluate(() => {
  const disclaimer = document.querySelector(".disclaimer");
  const ad = document.querySelector(".result-banner-ad");
  return Boolean(disclaimer && ad && (disclaimer.compareDocumentPosition(ad) & Node.DOCUMENT_POSITION_FOLLOWING));
});
if (!orderIsCorrect) throw new Error("광고가 결과 안내·제보 문구보다 앞에 배치됐습니다.");

await runSearch({ forceNoFill: true });
await page.waitForTimeout(300);
const failedBox = page.locator(".result-banner-ad");
if ((await failedBox.count()) !== 1 || (await failedBox.evaluate((element) => element.getBoundingClientRect().height)) !== 0) {
  throw new Error("No Fill 광고 영역이 완전히 접히지 않았습니다.");
}

await browser.close();
console.log("통과: 결과 배너 성공·No Fill·단일 배치를 확인했습니다.");
```

- [ ] **Step 2: Run the browser check and confirm the intended failure**

Start the app with the test ID:

```powershell
$env:VITE_TOSS_BANNER_AD_MODE='test'
$env:VITE_TOSS_BANNER_AD_GROUP_ID='ait-ad-test-banner-id'
npm run dev -- --host 127.0.0.1 --port 4173
```

In a second terminal run: `node scripts/check-banner-ad-flow.mjs`

Expected: FAIL because the result banner component is not yet mounted.

- [ ] **Step 3: Implement the focused React lifecycle component**

Create `src/components/ResultBannerAd.tsx`:

```tsx
import { useEffect, useRef, useState } from "react";
import { attachResultBannerAd, type ResultBannerAdHandle } from "../lib/platform";

const adGroupId = (import.meta.env.VITE_TOSS_BANNER_AD_GROUP_ID ?? "").trim();

export default function ResultBannerAd() {
  const targetRef = useRef<HTMLDivElement>(null);
  const [rendered, setRendered] = useState(false);

  useEffect(() => {
    const target = targetRef.current;
    if (!target || !adGroupId) return;

    let cancelled = false;
    let handle: ResultBannerAdHandle | null = null;
    setRendered(false);

    void attachResultBannerAd(target, adGroupId, {
      onRendered: () => {
        if (!cancelled) setRendered(true);
      },
      onFailed: () => {
        if (!cancelled) setRendered(false);
      },
    }).then((attached) => {
      if (cancelled) attached?.destroy();
      else handle = attached;
    });

    return () => {
      cancelled = true;
      handle?.destroy();
    };
  }, []);

  if (!adGroupId) return null;

  return (
    <div
      className={`result-banner-ad${rendered ? " is-rendered" : ""}`}
      aria-hidden={!rendered}
    >
      <div className="result-banner-ad__target" ref={targetRef} />
    </div>
  );
}
```

- [ ] **Step 4: Mount once after the existing disclaimer and add collapsed styles**

Import `ResultBannerAd` in `src/App.tsx` and add `<ResultBannerAd />` immediately after the closing `</p>` of `.disclaimer`.

Add to `src/App.css`:

```css
.result-banner-ad {
  width: 100%;
  height: 0;
  margin: 0;
  overflow: hidden;
  visibility: hidden;
}
.result-banner-ad.is-rendered {
  height: auto;
  margin-top: 32px;
  visibility: visible;
}
.result-banner-ad__target {
  width: 100%;
}
```

Add to `package.json` scripts:

```json
"check:ad-flow": "node scripts/check-banner-ad-flow.mjs"
```

- [ ] **Step 5: Run source, browser, type, and lint checks**

Run:

```powershell
npm run check:ads
npm run check:ad-flow
npm run typecheck
npm run lint
```

Expected: all PASS. Confirm the page shows one devtools banner only after a completed result and the no-fill run leaves a zero-height area.

- [ ] **Step 6: Commit the visible feature**

```powershell
git add -- src/components/ResultBannerAd.tsx src/lib/platform.ts src/App.tsx src/App.css scripts/check-banner-ad-flow.mjs package.json
git commit -m "feat: add result banner ad placement"
```

### Task 4: Policy Documentation, Release Build, and Regression Verification

**Files:**
- Modify: `README.md`
- Modify: `AGENTS.md`
- Modify: `docs/APPS_IN_TOSS_TEST_GUIDE.md`
- Modify: `docs/RELEASE_CHECKLIST.md`
- Modify: `docs/앱인토스_콘솔_규정.md`
- Modify: `docs/조건선택_개선_및_검증.md`
- Modify: `docs/최종_완료_보고.md`

**Interfaces:**
- Consumes: final environment contract and implemented result banner behavior
- Produces: operator instructions for test QR, console-issued live ID, build, upload, and rollback

- [ ] **Step 1: Update current-status and operator documentation**

Make these exact semantic updates:

- `README.md`: change `광고와 결제 | 미적용` to `배너 광고 | 검색 결과 하단 1개 연동, 운영 광고 그룹 ID 주입 후 출시` and add test/live build examples using both ad environment variables.
- `AGENTS.md`: move advertising from a future P1 item to a current update item and preserve the rule that first entry has no ad.
- `docs/APPS_IN_TOSS_TEST_GUIDE.md`: add console ad-group creation, up-to-two-hour registration delay, test ID QR build, live ID release build, single-banner render/click/back/no-fill checks.
- `docs/RELEASE_CHECKLIST.md`: replace “광고 없이” historical release language with the current rule: no first-entry ad, one result-end banner, test ID forbidden in live mode.
- `docs/앱인토스_콘솔_규정.md`, `docs/조건선택_개선_및_검증.md`, `docs/최종_완료_보고.md`: retain historical context but add a dated correction that current official WebView SDK supports banner ads and link the current official documents.

- [ ] **Step 2: Run documentation and source consistency searches**

Run:

```powershell
rg -n "현재.*전면형.*보상형만|배너형.*지원.*없|광고와 결제 \| 미적용" README.md AGENTS.md docs -g "*.md"
rg -n "ait-ad-test-banner-id" src
npm run check:ads
```

Expected: the first search has no uncorrected current claim, the second search returns no source-code hardcoding, and the ad integration check passes.

- [ ] **Step 3: Run the full existing frontend regression suite**

With the test-mode dev server still running on port 4173, run:

```powershell
npm run typecheck
npm run lint
$env:AUDIT_URL='http://127.0.0.1:4173/'
node scripts/audit-spacing.mjs
node scripts/check-saved-flow.mjs
node scripts/check-integrated-flow.mjs
node scripts/check-entry-routes.mjs
node scripts/check-console-clean.mjs
node scripts/check-banner-ad-flow.mjs
```

Expected: every command exits 0. Existing save, share, map limit, settings, direct routes, and console cleanliness remain unchanged.

- [ ] **Step 4: Run backend safety regressions without editing backend source**

Run:

```powershell
python -m compileall -q backend/app backend/legacy backend/scripts
python backend/scripts/test_auth_saved_api.py
python backend/scripts/test_notification_worker.py
python backend/scripts/test_nearby_stays.py
python backend/scripts/smoke_release_api.py
```

Expected: all tests PASS and the deployed API smoke test exits 0.

- [ ] **Step 5: Build a test-ad `.ait` bundle**

Run in a clean PowerShell process so `.env.local` cannot silently override the ad pair:

```powershell
$env:VITE_API_BASE_URL='https://clearroute-api-production.up.railway.app'
$env:VITE_ALLOW_DEMO='false'
$env:VITE_TOSS_BANNER_AD_MODE='test'
$env:VITE_TOSS_BANNER_AD_GROUP_ID='ait-ad-test-banner-id'
npm run build
Get-Item .\clearroute.ait | Select-Object FullName,Length,LastWriteTime
```

Expected: typecheck, environment validation, Vite build, and `ait build` all pass; `clearroute.ait` has a fresh timestamp. This file is for console QR testing only, not live release.

- [ ] **Step 6: Review diff and commit documentation**

Run:

```powershell
git diff --check
git status --short
git diff --stat
```

Then commit only the intended source, test, and documentation changes:

```powershell
git add -- README.md AGENTS.md docs/APPS_IN_TOSS_TEST_GUIDE.md docs/RELEASE_CHECKLIST.md docs/앱인토스_콘솔_규정.md docs/조건선택_개선_및_검증.md docs/최종_완료_보고.md
git commit -m "docs: add Apps in Toss banner release guide"
```

- [ ] **Step 7: Record the external live-release gate**

Do not upload or publish automatically. Report these remaining console-only actions:

1. Confirm settlement information review is complete.
2. Create one WebView list banner ad group in the ClearRoute app.
3. Wait up to two hours for the ad group registration.
4. Rebuild with `VITE_TOSS_BANNER_AD_MODE=live` and the console-issued ID.
5. Upload the new `.ait`, perform Android/iOS QR checks, request review, and publish the approved update.

The currently live app remains unchanged until that new bundle is explicitly published in the Apps in Toss console.
