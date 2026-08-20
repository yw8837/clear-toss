// 화면 요소 겹침을 검사한다.
// 하단 고정 탭바(.bottom-nav)는 위치 고정 오버레이라 전체 페이지 캡처 좌표와
// 비교하면 잘못된 겹침으로 잡힌다. 실제 뷰포트 기준으로만 따로 검사한다.
import { chromium } from 'playwright';
import fs from 'node:fs';

const OUT = process.argv[2] || 'C:/Users/최용우/Desktop/Toss/클리어루트/shots';
fs.mkdirSync(OUT, { recursive: true });

const check = () => {
  const collect = (selector) => {
    const out = [];
    document.querySelectorAll(selector).forEach((node) => {
      if (!(node instanceof HTMLElement)) return;
      if (node.children.length > 0 && !node.classList.contains('chip')) return;
      const r = node.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return;
      out.push({ t: (node.innerText || '').trim().slice(0, 20), r });
    });
    return out;
  };

  // 고정 탭바를 제외한 본문 요소끼리만 겹침을 본다.
  const body = collect(
    '.topbar *, .search-panel button:not(.main-cta), .search-panel legend span, .chip, .filter-hint, .results p, .results h3'
  );
  const issues = [];
  for (let i = 0; i < body.length; i++) {
    for (let j = i + 1; j < body.length; j++) {
      const a = body[i].r;
      const b = body[j].r;
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > 2 && oy > 2) issues.push(`${body[i].t} <-> ${body[j].t}`);
    }
  }

  // 스크롤을 끝까지 내렸을 때 마지막 버튼이 탭바에 가리는지 확인한다.
  window.scrollTo(0, document.body.scrollHeight);
  const nav = document.querySelector('.bottom-nav')?.getBoundingClientRect();
  const cta = document.querySelector('.main-cta')?.getBoundingClientRect();
  const ctaBlocked =
    nav && cta ? Math.min(nav.bottom, cta.bottom) - Math.max(nav.top, cta.top) > 2 : false;

  return { issues: [...new Set(issues)].slice(0, 12), ctaBlocked };
};

for (const [name, width, height] of [
  ['360', 360, 780],
  ['390', 390, 844],
  ['430', 430, 932],
]) {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
  await page.goto('http://127.0.0.1:5175/', { waitUntil: 'networkidle' });
  console.log(`home_${name}`, JSON.stringify(await page.evaluate(check)));

  await page.getByRole('button', { name: '가기 전에 알아보기' }).first().click();
  await page.waitForTimeout(350);
  await page.screenshot({ path: `${OUT}/check_${name}.png`, fullPage: true });
  console.log(`check_${name}`, JSON.stringify(await page.evaluate(check)));

  await page.getByRole('button', { name: '직접 고르기' }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${OUT}/detail_${name}.png`, fullPage: true });
  console.log(`detail_${name}`, JSON.stringify(await page.evaluate(check)));

  await browser.close();
}
console.log('done');
