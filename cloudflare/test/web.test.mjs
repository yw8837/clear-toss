import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import web from '../web.mjs';
import { handleApiRequest } from '../gateway.mjs';

const env = {
  API: { fetch: async () => new Response('api') },
  ASSETS: { fetch: async () => new Response('screen') },
};
const get = async (path, init) => web.fetch(new Request(`https://web.example${path}`, init), env);

test('장소·지역 페이지만 API로 보내고 나머지는 화면이 답한다', async () => {
  for (const path of ['/place/126508', '/place/126508/manage', '/embed/place/126508', '/report', '/report/busan', '/en/embed/place/126508', '/region', '/region/%EB%B6%80%EC%82%B0/%EC%98%81%EB%8F%84', '/en/place/126508', '/en/region', '/en/region/busan', '/sitemap.xml', '/robots.txt', '/privacy']) {
    assert.equal(await (await get(path)).text(), 'api', path);
  }
  for (const path of ['/', '/check', '/en/find', '/en/place/1/manage', '/place/abc', '/api/v1/saved-trips', '/region/a/b/c']) {
    assert.equal(await (await get(path)).text(), 'screen', path);
  }
  assert.equal((await get('/place/1', { method: 'POST' })).status, 405);
});

test('API로 보내는 경로가 설정의 run_worker_first에 모두 있다', () => {
  const config = readFileSync(new URL('../wrangler.web.jsonc', import.meta.url), 'utf8');
  for (const path of ['/place/*', '/embed/*', '/region', '/region/*', '/en/*', '/sitemap.xml', '/robots.txt', '/terms', '/privacy']) {
    assert.ok(config.includes(`"${path}"`), path);
  }
});

test('없는 장소의 404 페이지는 503으로 바뀌지 않는다', async () => {
  const configured = { DATA_KEY: 'a', KAKAO_KEY: 'a', SOOYU_KEY: 'a', SUPABASE_PW: 'a' };
  const backend = (response) => ({ ...configured, CLEARROUTE_API: { getByName: () => ({ fetch: async () => response }) } });
  const request = () => new Request('https://api.example/place/1');
  const html = new Response('<h1>없음</h1>', { status: 404, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  assert.equal((await handleApiRequest(request(), backend(html))).status, 404);
  const crash = new Response('container crashed', { status: 500, headers: { 'Content-Type': 'text/plain' } });
  assert.equal((await handleApiRequest(request(), backend(crash))).status, 503);
});
