import assert from 'node:assert/strict';
import { after, beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';

const bundle = await build({
  configFile: false,
  logLevel: 'silent',
  define: {
    'import.meta.env.VITE_API_BASE_URL': JSON.stringify('https://api.example.test'),
    'import.meta.env.DEV': 'false',
    'import.meta.env.VITE_ALLOW_DEMO': 'false',
  },
  build: {
    write: false,
    minify: false,
    lib: { entry: fileURLToPath(new URL('../src/lib/api.ts', import.meta.url)), formats: ['es'] },
  },
});
const code = bundle[0].output.find((item) => item.type === 'chunk').code;
const api = await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`);
const originalFetch = globalThis.fetch;
const originalWindow = globalThis.window;
let timeoutMs;
let cleared;
beforeEach(() => {
  timeoutMs = 0;
  cleared = false;
  globalThis.window = {
    setTimeout: (_callback, ms) => { timeoutMs = ms; return 7; },
    clearTimeout: (id) => { assert.equal(id, 7); cleared = true; },
  };
});
after(() => {
  globalThis.fetch = originalFetch;
  if (originalWindow === undefined) delete globalThis.window;
  else globalThis.window = originalWindow;
});

test('place search allows container startup and preserves query/results', async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(new URL(url).searchParams.get('query'), '국립중앙박물관');
    assert.ok(options.signal instanceof AbortSignal);
    return Response.json({ data: [{ name: '국립중앙박물관', address: '서울 용산구', x: '126.98', y: '37.52' }] });
  };
  const results = await api.searchReportLocations(' 국립중앙박물관 ');
  assert.equal(results[0].name, '국립중앙박물관');
  assert.equal(timeoutMs, 35_000);
  assert.equal(cleared, true);
});

test('place search translates a browser network failure', async () => {
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(api.searchReportLocations('서울역'), /인터넷 연결.*다시 시도/);
  assert.equal(cleared, true);
});

test('recommendation translates a browser network failure', async () => {
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(api.recommendTrip({ region: '부산', needs: '휠체어' }), /인터넷 연결.*다시 시도/);
  assert.equal(cleared, true);
});

test('place search retains explicit server and timeout guidance', async () => {
  globalThis.fetch = async () => Response.json({ detail: '잠시 후 다시 검색해 주세요.' }, { status: 503 });
  await assert.rejects(api.searchReportLocations('서울역'), /잠시 후 다시 검색/);
  globalThis.fetch = async () => { throw new DOMException('aborted', 'AbortError'); };
  await assert.rejects(api.searchReportLocations('서울역'), /응답이 늦어지고/);
  assert.equal(cleared, true);
});
