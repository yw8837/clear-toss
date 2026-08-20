// 검색 버튼 클릭 후 무슨 일이 벌어지는지 진단한다.
import { chromium } from 'playwright';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 636, height: 1048 } });
page.on('console', (m) => console.log('CONSOLE', m.type(), m.text().slice(0, 200)));
page.on('requestfailed', (r) => console.log('REQFAIL', r.url().slice(0, 120), r.failure()?.errorText));
page.on('response', (r) => {
  if (r.url().includes('/api/')) console.log('RESP', r.status(), r.url().slice(0, 140));
});

await page.goto('http://localhost:5173/', { waitUntil: 'networkidle' });
await page.locator('.main-cta').first().click();
await page.waitForSelector('.search-panel');
await page.locator('.search-panel input').first().fill('국립중앙박물관');
await page.locator('.search-panel form .main-cta').first().click();
await page.waitForTimeout(60000);

const state = await page.evaluate(() => ({
  hasResults: !!document.querySelector('.results'),
  hasSkeleton: !!document.querySelector('.skeleton'),
  notice: document.querySelector('.notice')?.textContent?.trim() || null,
  bodyText: document.body.innerText.slice(0, 400),
}));
console.log(JSON.stringify(state, null, 2));
await browser.close();
