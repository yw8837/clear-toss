const BACKEND_KEYS = [
  'DATA_KEY', 'KAKAO_KEY', 'SOOYU_KEY',
  'SUPABASE_HOST', 'SUPABASE_PORT', 'SUPABASE_USER', 'SUPABASE_DB', 'SUPABASE_PW',
  'SUPABASE_URL', 'SUPABASE_SERVICE_KEY', 'SUPABASE_REPORT_BUCKET',
  'TOSS_LOGIN_ENABLED', 'TOSS_MESSAGING_ENABLED',
  'TOSS_MTLS_CERT_PEM', 'TOSS_MTLS_KEY_PEM', 'TOSS_UNLINK_CALLBACK_AUTH',
  'TOSS_WEATHER_TEMPLATE_CODE', 'TOSS_PLACE_TEMPLATE_CODE',
  'SESSION_TTL_DAYS', 'ALERT_MAX_MESSAGES_PER_USER',
  'CORS_ALLOW_ORIGINS', 'ENABLE_API_DOCS', 'WARMUP_ON_START',
  'RECOMMEND_CACHE_TTL', 'UPSTREAM_WAIT_SECONDS', 'UPSTREAM_CONCURRENCY',
  'FORWARDED_ALLOW_IPS', 'WEB_BASE_URL',
];
const REQUIRED_KEYS = ['DATA_KEY', 'KAKAO_KEY', 'SOOYU_KEY', 'SUPABASE_PW'];
const METHODS = ['GET', 'POST', 'PATCH', 'DELETE', 'OPTIONS'];
const HEADERS = ['accept', 'authorization', 'content-type'];

export function backendEnvironment(env) {
  return Object.fromEntries(BACKEND_KEYS
    .filter((key) => typeof env[key] === 'string' && env[key] !== '')
    .map((key) => [key, env[key]]));
}

export function backendRequest(request) {
  const forwarded = new Request(request);
  // The container is reachable only via this Worker. Uvicorn may trust this
  // private proxy, but must never trust a client-supplied forwarding chain.
  const clientIp = request.headers.get('CF-Connecting-IP');
  for (const header of ['X-Forwarded-For', 'X-Real-IP', 'Forwarded', 'cf-container-target-port']) {
    forwarded.headers.delete(header);
  }
  if (clientIp) forwarded.headers.set('X-Forwarded-For', clientIp);
  forwarded.headers.set('X-Forwarded-Proto', 'https');
  return forwarded;
}

function responseHeaders(request, env) {
  const headers = new Headers({
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    Vary: 'Origin',
  });
  const origin = request.headers.get('Origin');
  const allowed = (env.CORS_ALLOW_ORIGINS ?? '').split(',').map((value) => value.trim());
  if (origin && allowed.includes(origin)) {
    headers.set('Access-Control-Allow-Origin', origin);
  }
  return headers;
}

function unavailable(headers) {
  headers.set('Retry-After', '3');
  return Response.json({ detail: '서버에 연결하지 못했어요. 잠시 후 다시 시도해 주세요.' },
    { status: 503, headers });
}

export async function handleApiRequest(request, env) {
  const headers = responseHeaders(request, env);
  if (request.method === 'OPTIONS') {
    const method = request.headers.get('Access-Control-Request-Method') ?? '';
    const requestedHeaders = (request.headers.get('Access-Control-Request-Headers') ?? '')
      .split(',').map((value) => value.trim().toLowerCase()).filter(Boolean);
    if (!headers.has('Access-Control-Allow-Origin') || !METHODS.includes(method) ||
      requestedHeaders.some((header) => !HEADERS.includes(header))) {
      return new Response(null, { status: 403, headers });
    }
    headers.set('Access-Control-Allow-Methods', METHODS.join(', '));
    headers.set('Access-Control-Allow-Headers', 'Accept, Authorization, Content-Type');
    headers.set('Access-Control-Max-Age', '600');
    return new Response(null, { status: 204, headers });
  }
  if (!REQUIRED_KEYS.every((key) => typeof env[key] === 'string' && env[key].trim())) {
    return Response.json({ detail: '서버 연결을 준비 중이에요. 잠시 후 다시 시도해 주세요.' },
      { status: 503, headers });
  }
  try {
    // One named instance preserves in-memory caches without unbounded scaling.
    const response = await env.CLEARROUTE_API.getByName('production').fetch(backendRequest(request));
    // Container SDK failures resolve to plain-text error Responses rather than
    // throwing. Do not expose those internals or lose browser-readable CORS.
    // FastAPI JSON errors retain their authentication/rate-limit semantics, and
    // its HTML error pages keep the 404 that search engines need.
    const contentType = (response.headers.get('Content-Type') ?? '').toLowerCase();
    if (response.status >= 400 && !/^(application\/json|text\/html)/.test(contentType)) {
      await response.body?.cancel();
      return unavailable(headers);
    }
    return response;
  } catch {
    return unavailable(headers);
  }
}
