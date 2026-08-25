// 화면 폭별로 텍스트 요소의 겹침과 세로 간격을 측정해 가독성 문제를 찾는다.
import { chromium } from "playwright";

const BASE = process.env.AUDIT_URL ?? "http://localhost:5174/";
const WIDTHS = [360, 390, 430];
const MIN_GAP = 8;

const STEPS = [
  { name: "홈", actions: [] },
  { name: "알아보기", actions: [{ text: "알아보기" }] },
  {
    name: "알아보기-조건펼침",
    actions: [{ text: "알아보기" }, { text: "직접 고르기", optional: true }],
  },
  { name: "앱정보", actions: [{ text: "앱 정보" }] },
  { name: "내정보", actions: [{ text: "내 정보" }] },
];

async function collect(page) {
  return page.evaluate((minGap) => {
    const nodes = Array.from(
      document.querySelectorAll(
        "h1, h2, h3, p, label, span, b, li, button, input, a",
      ),
    ).filter((el) => {
      const rect = el.getBoundingClientRect();
      if (rect.width < 4 || rect.height < 4) return false;
      const style = getComputedStyle(el);
      if (style.visibility === "hidden" || style.display === "none")
        return false;
      // 화면에 고정된 메뉴·광고와 개발 도구는 본문 흐름과 무관하므로 제외한다.
      let node = el;
      while (node && node !== document.body) {
        const nodeStyle = getComputedStyle(node);
        if (nodeStyle.position === "fixed" || nodeStyle.position === "sticky") {
          return false;
        }
        node = node.parentElement;
      }
      const text = (el.textContent ?? "").trim();
      return text.length > 0 || el.tagName === "INPUT";
    });

    const items = nodes.map((el) => {
      const rect = el.getBoundingClientRect();
      return {
        tag: el.tagName.toLowerCase(),
        cls:
          el.className && typeof el.className === "string" ? el.className : "",
        text: (el.textContent ?? "").trim().slice(0, 28),
        top: rect.top + window.scrollY,
        bottom: rect.bottom + window.scrollY,
        left: rect.left,
        right: rect.right,
      };
    });

    const problems = [];
    for (let i = 0; i < items.length; i += 1) {
      for (let j = i + 1; j < items.length; j += 1) {
        const a = items[i];
        const b = items[j];
        const nodeA = nodes[i];
        const nodeB = nodes[j];
        if (nodeA.contains(nodeB) || nodeB.contains(nodeA)) continue;
        // 같은 줄에 나란히 놓인 요소는 세로 간격 기준 대상이 아니다.
        if (Math.abs(a.top - b.top) < 6 && Math.abs(a.bottom - b.bottom) < 6) {
          continue;
        }

        const horizontalOverlap =
          Math.min(a.right, b.right) - Math.max(a.left, b.left) > 6;
        if (!horizontalOverlap) continue;

        const verticalOverlap =
          Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (verticalOverlap > 1) {
          problems.push({
            type: "overlap",
            a: a.text,
            b: b.text,
            value: Math.round(verticalOverlap),
          });
          continue;
        }

        const gap = a.bottom <= b.top ? b.top - a.bottom : a.top - b.bottom;
        if (gap >= 0 && gap < minGap) {
          problems.push({
            type: "tight",
            a: a.text,
            b: b.text,
            value: Math.round(gap),
          });
        }
      }
    }
    return problems;
  }, MIN_GAP);
}

const browser = await chromium.launch();
let failures = 0;

for (const width of WIDTHS) {
  const context = await browser.newContext({
    viewport: { width, height: 900 },
    deviceScaleFactor: 2,
  });
  const page = await context.newPage();

  for (const step of STEPS) {
    await page.goto(BASE, { waitUntil: "networkidle" });
    let skipped = false;
    for (const action of step.actions) {
      const target = page.getByRole("button", { name: action.text }).first();
      if ((await target.count()) === 0) {
        if (action.optional) continue;
        skipped = true;
        break;
      }
      await target.click();
      await page.waitForTimeout(220);
    }
    if (skipped) {
      console.log(`SKIP ${width}px ${step.name}`);
      continue;
    }

    await page.waitForTimeout(260);
    const problems = await collect(page);
    if (problems.length) {
      failures += problems.length;
      console.log(`FAIL ${width}px ${step.name}: ${problems.length}건`);
      for (const problem of problems.slice(0, 12)) {
        console.log(
          `  - ${problem.type} ${problem.value}px | "${problem.a}" ↔ "${problem.b}"`,
        );
      }
    } else {
      console.log(`OK   ${width}px ${step.name}`);
    }
  }

  await context.close();
}

await browser.close();

if (failures) {
  console.log(`\n총 ${failures}건의 간격·겹침 문제를 확인했습니다.`);
  process.exit(1);
}
console.log("\n모든 화면에서 텍스트 겹침이 없고 최소 간격을 지켰습니다.");
