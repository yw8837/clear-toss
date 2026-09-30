import assert from 'node:assert/strict';
import test from 'node:test';

const gateway = await import('../gateway.mjs').catch((error) => {
  if (error.code === 'ERR_MODULE_NOT_FOUND') return {};
  throw error;
});
const origin = 'https://clearroute.web.tossmini.com';
const configured = {
  CORS_ALLOW_ORIGINS: origin,
  DATA_KEY: 'test-tour', KAKAO_KEY: 'test-kakao',
  SOOYU_KEY: 'test-nursing', SUPABASE_PW: 'test-db',
};

test('only backend configuration, not Cloudflare bindings, reaches the container', () => {
  assert.equal(typeof gateway.backendEnvironment, 'function');
  const values = gateway.backendEnvironment({ ...configured,
    TOSS_MTLS_KEY_PEM: 'test-private-key', UNRELATED_SECRET: 'must-not-transfer',
    CLEARROUTE_API: { getByName() {} },
  });
  assert.equal(values.KAKAO_KEY, 'test-kakao');
  assert.equal(values.TOSS_MTLS_KEY_PEM, 'test-private-key');
  assert.equal(values.UNRELATED_SECRET, undefined);
  assert.equal(values.CLEARROUTE_API, undefined);
});

test('proxy strips spoofed IP headers and forwards only the Cloudflare client IP', async () => {
  assert.equal(typeof gateway.backendRequest, 'function');
  const request = new Request('https://api.example/api/v1/auth/toss/exchange', {
    method: 'POST', body: '{"authorizationCode":"test-code"}',
    headers: { Authorization: 'Bearer test-session',
      'CF-Connecting-IP': '203.0.113.8', 'X-Forwarded-For': 'spoofed',
      'X-Real-IP': 'spoofed', Forwarded: 'for=spoofed',
      'X-Forwarded-Proto': 'http' },
  });
  const forwarded = gateway.backendRequest(request);
  assert.equal(forwarded.headers.get('X-Forwarded-For'), '203.0.113.8');
  assert.equal(forwarded.headers.get('X-Real-IP'), null);
  assert.equal(forwarded.headers.get('Forwarded'), null);
  assert.equal(forwarded.headers.get('X-Forwarded-Proto'), 'https');
  assert.equal(forwarded.headers.get('Authorization'), 'Bearer test-session');
  assert.equal(await forwarded.text(), '{"authorizationCode":"test-code"}');
});

test('preflight returns immediately without starting a container', async () => {
  assert.equal(typeof gateway.handleApiRequest, 'function');
  const response = await gateway.handleApiRequest(new Request('https://api.example/api/v1/saved', {
    method: 'OPTIONS', headers: { Origin: origin,
      'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'authorization,content-type' },
  }), configured);
  assert.equal(response.status, 204);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), origin);
  assert.match(response.headers.get('Access-Control-Allow-Headers'), /Authorization/i);
});

test('unlisted origins cannot pass a preflight', async () => {
  assert.equal(typeof gateway.handleApiRequest, 'function');
  const response = await gateway.handleApiRequest(new Request('https://api.example/api/v1/saved', {
    method: 'OPTIONS', headers: { Origin: 'https://untrusted.example' },
  }), configured);
  assert.equal(response.status, 403);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), null);
});

test('missing secrets fail closed instead of starting an unconfigured backend', async () => {
  assert.equal(typeof gateway.handleApiRequest, 'function');
  const response = await gateway.handleApiRequest(new Request('https://api.example/healthz'), {});
  assert.equal(response.status, 503);
  assert.equal(response.headers.get('Cache-Control'), 'no-store');
});

test('requests retain path, query, status, and response body through the proxy', async () => {
  assert.equal(typeof gateway.handleApiRequest, 'function');
  const response = await gateway.handleApiRequest(new Request('https://api.example/api/v1/report-locations/search?query=Seoul'), {
    ...configured,
    CLEARROUTE_API: { getByName(name) {
      assert.equal(name, 'production');
      return { async fetch(request) {
        assert.equal(new URL(request.url).pathname, '/api/v1/report-locations/search');
        assert.equal(new URL(request.url).searchParams.get('query'), 'Seoul');
        return Response.json({ locations: [{ name: 'Seoul Station' }] });
      } };
    } },
  });
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { locations: [{ name: 'Seoul Station' }] });
});

test('container startup failure returns a readable CORS error without leaking internals', async () => {
  assert.equal(typeof gateway.handleApiRequest, 'function');
  const response = await gateway.handleApiRequest(new Request('https://api.example/healthz', {
    headers: { Origin: origin },
  }), { ...configured, CLEARROUTE_API: { getByName() { return {
    async fetch() { throw new Error('sensitive-upstream-details'); },
  }; } } });
  assert.equal(response.status, 503);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), origin);
  assert.equal(response.headers.get('Retry-After'), '3');
  assert.doesNotMatch(await response.text(), /sensitive-upstream-details/);
});

test('proxy without a trusted IP does not forward a user-supplied client address', () => {
  assert.equal(typeof gateway.backendRequest, 'function');
  const request = gateway.backendRequest(new Request('https://api.example/healthz', {
    headers: { 'X-Forwarded-For': 'spoofed' },
  }));
  assert.equal(request.headers.get('X-Forwarded-For'), null);
});

test('public requests cannot override the SDK container port', () => {
  const forwarded = gateway.backendRequest(new Request('https://api.example/healthz', {
    headers: { 'cf-container-target-port': '9999' },
  }));
  assert.equal(forwarded.headers.get('cf-container-target-port'), null);
});

for (const status of [500, 503, 429]) {
  test(`resolved SDK ${status} is sanitized and readable by the app`, async () => {
    const response = await gateway.handleApiRequest(new Request('https://api.example/healthz', {
      headers: { Origin: origin },
    }), { ...configured, CLEARROUTE_API: { getByName() { return {
      async fetch() { return new Response('Failed to start: internal-detail', { status }); },
    }; } } });
    assert.equal(response.status, 503);
    assert.equal(response.headers.get('Access-Control-Allow-Origin'), origin);
    assert.equal(response.headers.get('Cache-Control'), 'no-store');
    assert.equal(response.headers.get('Retry-After'), '3');
    assert.doesNotMatch(await response.text(), /internal-detail/);
  });
}

for (const status of [401, 429, 503]) {
  test(`FastAPI JSON ${status} keeps its status and guidance`, async () => {
    const response = await gateway.handleApiRequest(new Request('https://api.example/api/v1/auth/session', {
      headers: { Origin: origin },
    }), { ...configured, CLEARROUTE_API: { getByName() { return {
      async fetch() { return Response.json({ detail: '앱 안내 문구' }, { status }); },
    }; } } });
    assert.equal(response.status, status);
    assert.deepEqual(await response.json(), { detail: '앱 안내 문구' });
  });
}
