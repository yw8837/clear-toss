"""클리어루트의 독립 REST API.
기존 MCP 추천 엔진을 보존하면서 WebView·일반 웹·다른 AI가 모두 사용할 수 있는 HTTP 경계를 제공한다.
"""
from __future__ import annotations

import asyncio
import copy
import hmac
import json
import os
import re
import sys
import time
from collections import OrderedDict, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import legal, place_pages, rewards, user_store
from .field_store import attach_field_checks, build_field_check, find_field_check, save_field_check
from .measurements import STANDARD, MeasurementError
from .report_store import find_report, save_report
from .reports import ReportError, build_report
from .toss_partner import TossPartnerError, exchange_login, login_enabled, messaging_enabled
from .trip_snapshot import place_signature, weather_signature
from .usage import UsageBody, add_usage

LEGACY_DIR = Path(__file__).resolve().parents[1] / 'legacy'
sys.path.insert(0, str(LEGACY_DIR))

ENABLE_API_DOCS = os.getenv('ENABLE_API_DOCS', 'false').strip().lower() == 'true'
app = FastAPI(
    title='ClearRoute API',
    version='1.0.0',
    docs_url='/docs' if ENABLE_API_DOCS else None,
    redoc_url=None,
    openapi_url='/openapi.json' if ENABLE_API_DOCS else None,
)
app.include_router(legal.router)
app.include_router(place_pages.router)
origins = [item.strip() for item in os.getenv('CORS_ALLOW_ORIGINS', '').split(',') if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=['GET', 'POST', 'PATCH', 'DELETE'],
    allow_headers=['Accept', 'Authorization', 'Content-Type'],
)

ALLOWED_NEEDS = frozenset({'휠체어', '영유아', '임산부', '고령'})
# 화면에서 쓰는 세부 시설 조건. 결과를 지우지 않고 정렬 힌트로만 쓴다.
ALLOWED_DETAILS = (
    '경사로', '엘리베이터', '장애인 화장실', '장애인 주차',
    '수유실', '기저귀교환대', '점자블록', '휠체어 대여',
)
REQUIRED_SECRET_NAMES = ('DATA_KEY', 'KAKAO_KEY', 'SOOYU_KEY', 'SUPABASE_PW')
PLACEHOLDER_SECRET_MARKERS = (
    'replace_with_',
    'your_',
    'your-',
    'changeme',
    'example',
)
RATE_LIMIT_WINDOW_SECONDS = 60.0
RATE_LIMIT_REQUESTS = 30
REPORT_LIMIT_WINDOW_SECONDS = 3600.0
REPORT_LIMIT_REQUESTS = 5
MAX_SAVED_REQUEST_BYTES = 16 * 1024
MAX_SAVED_RESULT_BYTES = 512 * 1024
UUID_PATTERN = re.compile(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$'
)
_request_times: dict[str, deque[float]] = defaultdict(deque)
_report_times: dict[str, deque[float]] = defaultdict(deque)
_auth_times: dict[str, deque[float]] = defaultdict(deque)
_usage_times: dict[str, deque[float]] = defaultdict(deque)
_rate_limit_lock = asyncio.Lock()


class TossExchangeBody(BaseModel):
    authorizationCode: str = Field(min_length=8, max_length=4096)
    referrer: str = Field(pattern=r'^(DEFAULT|SANDBOX)$')


class SavedTripBody(BaseModel):
    id: str | None = Field(default=None, max_length=100)
    request: dict[str, Any]
    result: dict[str, Any]
    weatherAlert: bool = False
    placeAlert: bool = False
    notificationAgreed: bool = False


class AlertUpdateBody(BaseModel):
    weather: bool = False
    place: bool = False
    agreed: bool = False


class TossUnlinkBody(BaseModel):
    userKey: int = Field(ge=0)
    referrer: str = Field(pattern=r'^(UNLINK|WITHDRAWAL_TERMS|WITHDRAWAL_TOSS)$')


@app.middleware('http')
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    # 시설 홈페이지에 붙이는 안내만 다른 사이트 안에서 열린다.
    if 'frame-ancestors *' not in response.headers.get('Content-Security-Policy', ''):
        response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'no-referrer')
    response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
    if request.url.path in {'/terms', '/privacy'}:
        response.headers.setdefault(
            'Content-Security-Policy',
            "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'none'",
        )
    if request.url.path.startswith('/api/'):
        response.headers.setdefault('Cache-Control', 'no-store')
    return response


async def _enforce_limit(
    request: Request,
    bucket: dict[str, deque[float]],
    window: float,
    allowance: int,
    message: str,
) -> None:
    client_key = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    async with _rate_limit_lock:
        timestamps = bucket[client_key]
        while timestamps and now - timestamps[0] >= window:
            timestamps.popleft()
        if len(timestamps) >= allowance:
            retry_after = max(1, int(window - (now - timestamps[0])))
            raise HTTPException(
                status_code=429,
                detail=message,
                headers={'Retry-After': str(retry_after)},
            )
        timestamps.append(now)


async def _enforce_rate_limit(request: Request) -> None:
    await _enforce_limit(
        request,
        _request_times,
        RATE_LIMIT_WINDOW_SECONDS,
        RATE_LIMIT_REQUESTS,
        '요청이 너무 많아요. 잠시 후 다시 시도해 주세요.',
    )


def _ensure_backend_config() -> None:
    missing = []
    for name in REQUIRED_SECRET_NAMES:
        value = os.getenv(name, '').strip()
        normalized = value.lower()
        if not value or any(marker in normalized for marker in PLACEHOLDER_SECRET_MARKERS):
            missing.append(name)
    if missing:
        raise RuntimeError('backend secrets are not configured')


# 추천 결과 보관소.
# 접근성 정보는 분 단위로 바뀌지 않으므로 잠시 보관해도 안전하다.
# 같은 조건을 다시 검색하면 외부 공공 API를 다시 부르지 않는다.
RECOMMEND_CACHE_TTL_SECONDS = int(os.getenv('RECOMMEND_CACHE_TTL', '1800'))
RECOMMEND_CACHE_MAX_ENTRIES = 200

# 외부 공공 API를 기다리는 최대 시간.
# 앞단 게이트웨이가 30초 안팎에서 연결을 끊으므로 그보다 짧게 잡는다.
UPSTREAM_WAIT_SECONDS = int(os.getenv('UPSTREAM_WAIT_SECONDS', '26'))

# 예열을 몇 갈래로 나눠 돌릴지 정한다.
# 너무 많이 나누면 상류 공공 API가 힘들어하고, 적으면 준비가 늦어진다.
WARMUP_WORKERS = int(os.getenv('WARMUP_WORKERS', '4'))

# 지금 조회 중인 조건을 적어 둔다.
# 같은 조건이 겹쳐 들어오면 새로 부르지 않고 앞선 작업의 결과를 함께 쓴다.
_inflight: dict[tuple[str, str, str, str], "asyncio.Future[dict[str, Any]]"] = {}

_recommend_cache: "OrderedDict[tuple[str, str, str, str], tuple[float, dict[str, Any]]]" = OrderedDict()


def _cache_lookup(key: tuple[str, str, str, str]) -> dict[str, Any] | None:
    """보관된 결과가 아직 쓸 만하면 돌려준다."""
    entry = _recommend_cache.get(key)
    if entry is None:
        return None
    saved_at, value = entry
    if time.monotonic() - saved_at > RECOMMEND_CACHE_TTL_SECONDS:
        # 시간이 지났어도 지우지 않는다. 새로 부르다 실패하면 이 값이라도 쓴다.
        return None
    _recommend_cache.move_to_end(key)
    return value


def _cache_lookup_stale(key: tuple[str, str, str, str]) -> dict[str, Any] | None:
    """보관 시간이 지난 결과라도 있으면 돌려준다.

    새로 부르는 데 실패했을 때만 쓴다. 접근성 정보는 하루 이틀 사이에 바뀌는
    값이 아니므로, 조금 오래된 안내가 빈 화면보다 낫다.
    """
    entry = _recommend_cache.get(key)
    if entry is None:
        return None
    return entry[1]


def _cache_store(key: tuple[str, str, str, str], value: dict[str, Any]) -> None:
    """결과를 보관한다. 오래된 것부터 밀어낸다."""
    _recommend_cache[key] = (time.monotonic(), value)
    _recommend_cache.move_to_end(key)
    while len(_recommend_cache) > RECOMMEND_CACHE_MAX_ENTRIES:
        _recommend_cache.popitem(last=False)


def _run_recommendation(region: str, needs: str, date: str, origin: str) -> dict[str, Any]:
    try:
        _ensure_backend_config()
        from server import _recommend  # 기존 검증·동선 엔진을 직접 재사용
        return _recommend(region, needs, date, origin)
    except Exception as exc:  # 내부 키·외부 API 상세는 클라이언트에 노출하지 않는다.
        raise RuntimeError('recommendation engine unavailable') from exc


async def _fetch_shared(
    key: tuple[str, str, str, str],
    region: str,
    needs: str,
    date: str,
    origin: str,
    timeout: float,
) -> dict[str, Any]:
    """같은 조건은 한 번만 부르고 결과를 함께 쓴다.

    예열이 이미 어떤 지역을 부르는 중인데 마침 그 지역으로 사용자가 들어오면,
    똑같은 요청을 하나 더 만들 이유가 없다. 앞선 작업이 끝나기를 기다렸다가
    같은 결과를 쓰면 상류 부담도 줄고 응답도 빨라진다.
    """
    existing = _inflight.get(key)
    if existing is not None:
        # 앞선 작업이 끝나기를 기다린다. 그 작업이 실패해도 이쪽은 영향을 받지 않는다.
        return await asyncio.wait_for(asyncio.shield(existing), timeout=timeout)

    loop = asyncio.get_running_loop()
    future: "asyncio.Future[dict[str, Any]]" = loop.create_future()
    _inflight[key] = future

    async def _run() -> None:
        try:
            value = await asyncio.to_thread(_run_recommendation, region, needs, date, origin)
        except BaseException as exc:  # noqa: BLE001
            if not future.done():
                future.set_exception(exc)
        else:
            _cache_store(key, value)
            if not future.done():
                future.set_result(value)
        finally:
            _inflight.pop(key, None)

    asyncio.create_task(_run())
    return await asyncio.wait_for(asyncio.shield(future), timeout=timeout)


# 서버가 켜지면 자주 찾는 지역을 미리 조회해 둔다.
# 첫 사용자가 20초 넘게 기다리는 일을 줄이기 위한 준비 과정이다.
# 전국 광역 17곳을 모두 준비해 둔다. 어느 지역에서 들어와도 첫 사용자가
# 기다리지 않게 하려는 것이다. 사람이 가장 많이 찾는 곳을 앞에 둔다.
WARMUP_REGIONS = [
    ('서울', '휠체어'), ('경기', '휠체어'), ('부산', '휠체어'),
    ('제주', '휠체어'), ('인천', '휠체어'), ('서울', '영유아'),
    ('대구', '휠체어'), ('대전', '휠체어'), ('광주', '휠체어'),
    ('울산', '휠체어'), ('세종', '휠체어'), ('강원', '휠체어'),
    ('충북', '휠체어'), ('충남', '휠체어'), ('전북', '휠체어'),
    ('전남', '휠체어'), ('경북', '휠체어'), ('경남', '휠체어'),
    ('경기', '영유아'), ('부산', '영유아'),
]

# 예열은 보관 시간의 절반쯤 지났을 때 다시 돌려 항상 최신 상태를 유지한다.
WARMUP_REFRESH_SECONDS = max(300, RECOMMEND_CACHE_TTL_SECONDS // 2)
WARMUP_ENABLED = os.getenv('WARMUP_ON_START', '1') == '1'


async def _warmup_one(region: str, needs: str) -> None:
    """지역 한 곳을 미리 조회해 보관한다."""
    key = (region, needs, '', '')
    if _cache_lookup(key) is not None:
        return
    try:
        await _fetch_shared(key, region, needs, '', '', timeout=120)
    except Exception:
        # 예열 실패는 서비스에 영향을 주지 않는다. 조용히 넘어간다.
        pass


async def _warmup_cache() -> None:
    """전국 지역을 여러 갈래로 나눠 미리 조회해 둔다.

    한 곳씩 차례로 돌면 스무 곳을 채우는 데 6분이 넘게 걸린다. 그동안 아직
    차례가 오지 않은 지역으로 들어온 사람은 여전히 오래 기다린다. 갈래를 나눠
    동시에 돌면 1분 남짓이면 준비가 끝난다.

    한 번 돌고 끝내지 않고 주기적으로 되풀이한다. 보관 시간이 지나 값이 낡기
    전에 미리 갈아 두면, 실제 사용자는 항상 준비된 결과를 받는다.
    """
    while True:
        queue: "asyncio.Queue[tuple[str, str]]" = asyncio.Queue()
        for item in WARMUP_REGIONS:
            queue.put_nowait(item)

        async def worker() -> None:
            while True:
                try:
                    region, needs = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return
                try:
                    await _warmup_one(region, needs)
                finally:
                    queue.task_done()

        workers = [asyncio.create_task(worker()) for _ in range(max(1, WARMUP_WORKERS))]
        await asyncio.gather(*workers, return_exceptions=True)
        await asyncio.sleep(WARMUP_REFRESH_SECONDS)


@app.on_event('startup')
async def _on_startup() -> None:
    if WARMUP_ENABLED:
        asyncio.create_task(_warmup_cache())


@app.get('/healthz')
def healthz() -> dict[str, str]:
    return {'status': 'ok', 'service': 'clearroute-api'}


def _bearer_token(request: Request) -> str:
    authorization = request.headers.get('Authorization', '').strip()
    prefix = 'Bearer '
    if not authorization.startswith(prefix):
        raise HTTPException(status_code=401, detail='토스 계정 연결이 필요해요.')
    token = authorization[len(prefix):].strip()
    if not token or len(token) > 256:
        raise HTTPException(status_code=401, detail='로그인 정보가 올바르지 않아요.')
    return token


async def _authenticated_user(request: Request) -> tuple[int, str]:
    token = _bearer_token(request)
    user_key = await asyncio.to_thread(user_store.session_user, token)
    if user_key is None:
        raise HTTPException(status_code=401, detail='토스 계정을 다시 연결해 주세요.')
    return user_key, token


def _verify_unlink_callback(request: Request) -> None:
    expected = os.getenv('TOSS_UNLINK_CALLBACK_AUTH', '').strip()
    received = request.headers.get('Authorization', '').strip()
    if not expected or not received or not hmac.compare_digest(received, expected):
        raise HTTPException(
            status_code=401,
            detail='연결 해제 콜백 인증에 실패했어요.',
            headers={'WWW-Authenticate': 'Basic'},
        )


async def _unlink_toss_user(request: Request, user_key: int, referrer: str) -> dict[str, Any]:
    _verify_unlink_callback(request)
    if referrer not in {'UNLINK', 'WITHDRAWAL_TERMS', 'WITHDRAWAL_TOSS'}:
        raise HTTPException(status_code=422, detail='연결 해제 경로가 올바르지 않아요.')
    try:
        await asyncio.to_thread(user_store.unlink_user, user_key)
    except user_store.UserStoreError as exc:
        raise HTTPException(status_code=503, detail='연결 해제 정보를 처리하지 못했어요.') from exc
    return {'data': {'unlinked': True}}


@app.get('/api/v1/auth/status')
def auth_status() -> dict[str, Any]:
    return {
        'data': {
            'loginEnabled': login_enabled(),
            'messagingEnabled': messaging_enabled(),
        }
    }


@app.post('/api/v1/auth/toss/exchange')
async def exchange_toss_login(request: Request, body: TossExchangeBody) -> dict[str, Any]:
    await _enforce_limit(
        request,
        _auth_times,
        RATE_LIMIT_WINDOW_SECONDS,
        10,
        '로그인 요청이 많아요. 잠시 후 다시 시도해 주세요.',
    )
    if not login_enabled():
        raise HTTPException(status_code=503, detail='토스 계정 연결을 준비하고 있어요.')
    try:
        user_key = await asyncio.to_thread(exchange_login, body.authorizationCode, body.referrer)
        session = await asyncio.to_thread(user_store.create_session, user_key)
    except TossPartnerError as exc:
        raise HTTPException(status_code=502, detail='토스 계정을 연결하지 못했어요. 다시 시도해 주세요.') from exc
    except user_store.UserStoreError as exc:
        raise HTTPException(status_code=503, detail='계정 정보를 저장하지 못했어요. 잠시 후 다시 시도해 주세요.') from exc
    return {'data': {'sessionToken': session['token'], 'expiresAt': session['expiresAt']}}


@app.get('/api/v1/auth/toss/unlink')
async def toss_unlink_callback_get(
    request: Request,
    userKey: int = Query(..., gt=0),
    referrer: str = Query(..., pattern=r'^(UNLINK|WITHDRAWAL_TERMS|WITHDRAWAL_TOSS)$'),
) -> dict[str, Any]:
    return await _unlink_toss_user(request, userKey, referrer)


@app.post('/api/v1/auth/toss/unlink')
async def toss_unlink_callback_post(
    request: Request,
    body: TossUnlinkBody,
) -> dict[str, Any]:
    if body.userKey == 0:
        _verify_unlink_callback(request)
        return {'data': {'unlinked': False}}
    return await _unlink_toss_user(request, body.userKey, body.referrer)


@app.get('/api/v1/auth/session')
async def read_auth_session(request: Request) -> dict[str, Any]:
    await _authenticated_user(request)
    return {'data': {'connected': True}}


@app.delete('/api/v1/auth/session')
async def delete_auth_session(request: Request) -> dict[str, Any]:
    _, token = await _authenticated_user(request)
    await asyncio.to_thread(user_store.revoke_session, token)
    return {'data': {'connected': False}}


@app.get('/api/v1/saved-trips')
async def read_saved_trips(request: Request) -> dict[str, Any]:
    user_key, _ = await _authenticated_user(request)
    try:
        items = await asyncio.to_thread(user_store.list_saved_trips, user_key)
    except user_store.UserStoreError as exc:
        raise HTTPException(status_code=503, detail='저장한 여행을 불러오지 못했어요.') from exc
    return {'data': items}


@app.post('/api/v1/saved-trips')
async def create_saved_trip(request: Request, body: SavedTripBody) -> dict[str, Any]:
    user_key, _ = await _authenticated_user(request)
    region = str(body.request.get('region') or '').strip()
    needs = str(body.request.get('needs') or '').strip()
    if not region or len(region) > 80 or needs not in ALLOWED_NEEDS:
        raise HTTPException(status_code=422, detail='저장할 여행 정보가 올바르지 않아요.')
    places = body.result.get('추천_관광지')
    if not isinstance(places, list) or len(places) > 20:
        raise HTTPException(status_code=422, detail='저장할 장소 정보가 올바르지 않아요.')
    request_size = len(json.dumps(body.request, ensure_ascii=False).encode('utf-8'))
    result_size = len(json.dumps(body.result, ensure_ascii=False).encode('utf-8'))
    if request_size > MAX_SAVED_REQUEST_BYTES or result_size > MAX_SAVED_RESULT_BYTES:
        raise HTTPException(status_code=413, detail='저장할 여행 정보가 너무 커요.')
    # 이전 버전의 로컬 저장 번호는 UUID가 아닐 수 있다. 이 경우 서버에서 새 번호를 만든다.
    trip_id = body.id if body.id and UUID_PATTERN.fullmatch(body.id) else None
    try:
        item = await asyncio.to_thread(
            user_store.save_trip,
            user_key,
            body.request,
            body.result,
            trip_id=trip_id,
            weather_signature=weather_signature(body.result),
            place_signature=place_signature(body.result),
            weather_alert=body.weatherAlert,
            place_alert=body.placeAlert,
            notification_agreed=body.notificationAgreed,
        )
    except user_store.SavedTripLimitError as exc:
        raise HTTPException(status_code=409, detail='저장한 여행은 20개까지 보관할 수 있어요.') from exc
    except user_store.UserStoreError as exc:
        raise HTTPException(status_code=503, detail='여행을 저장하지 못했어요. 잠시 후 다시 시도해 주세요.') from exc
    return {'data': item}


@app.delete('/api/v1/saved-trips/{trip_id}')
async def remove_saved_trip(request: Request, trip_id: str) -> dict[str, Any]:
    user_key, _ = await _authenticated_user(request)
    if not UUID_PATTERN.fullmatch(trip_id):
        raise HTTPException(status_code=422, detail='저장 번호가 올바르지 않아요.')
    try:
        deleted = await asyncio.to_thread(user_store.delete_saved_trip, user_key, trip_id)
    except user_store.UserStoreError as exc:
        raise HTTPException(status_code=503, detail='저장한 여행을 지우지 못했어요.') from exc
    if not deleted:
        raise HTTPException(status_code=404, detail='저장한 여행을 찾지 못했어요.')
    return {'data': {'deleted': True}}


@app.patch('/api/v1/saved-trips/{trip_id}/alerts')
async def change_saved_trip_alerts(
    request: Request,
    trip_id: str,
    body: AlertUpdateBody,
) -> dict[str, Any]:
    user_key, _ = await _authenticated_user(request)
    if not UUID_PATTERN.fullmatch(trip_id):
        raise HTTPException(status_code=422, detail='저장 번호가 올바르지 않아요.')
    try:
        item = await asyncio.to_thread(
            user_store.update_alerts,
            user_key,
            trip_id,
            weather_alert=body.weather,
            place_alert=body.place,
            notification_agreed=body.agreed,
        )
    except user_store.UserStoreError as exc:
        raise HTTPException(status_code=503, detail='알림 설정을 저장하지 못했어요.') from exc
    if item is None:
        raise HTTPException(status_code=404, detail='저장한 여행을 찾지 못했어요.')
    return {'data': item}


@app.get('/api/v1/trips/recommend')
async def recommend(
    request: Request,
    region: str = Query(..., min_length=1, max_length=80),
    needs: str = Query(..., min_length=1, max_length=30),
    date: str = Query('', pattern=r'^$|^\d{8}$'),
    origin: str = Query('', max_length=120),
    details: str = Query('', max_length=200),
) -> dict[str, Any]:
    await _enforce_rate_limit(request)
    clean_region = region.strip()
    clean_needs = needs.strip()
    clean_origin = origin.strip()
    if not clean_region:
        raise HTTPException(status_code=422, detail='지역을 입력해 주세요.')
    if clean_needs not in ALLOWED_NEEDS:
        raise HTTPException(status_code=422, detail='지원하지 않는 여행 조건입니다.')
    # 알 수 없는 값이 와도 요청을 막지 않고 조용히 무시한다.
    clean_details = [
        item.strip() for item in details.split(',')
        if item.strip() in ALLOWED_DETAILS
    ][:4]

    cache_key = (clean_region, clean_needs, date, clean_origin)
    result = _cache_lookup(cache_key)
    cache_hit = result is not None

    try:
        if result is None:
            # 앞단 게이트웨이가 30초쯤에서 연결을 끊는다. 그보다 먼저 손을 떼야
            # 사용자에게 무엇이라도 건넬 수 있다.
            result = await _fetch_shared(
                cache_key,
                clean_region,
                clean_needs,
                date,
                clean_origin,
                timeout=UPSTREAM_WAIT_SECONDS,
            )
    except asyncio.TimeoutError as exc:
        # 시간 안에 못 받았으면 예전에 받아 둔 결과라도 보여준다.
        fallback = _cache_lookup_stale(cache_key)
        if fallback is not None:
            result = fallback
            cache_hit = True
        else:
            raise HTTPException(
                status_code=504,
                detail='추천 데이터 응답이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.',
            ) from exc
    except RuntimeError as exc:
        fallback = _cache_lookup_stale(cache_key)
        if fallback is not None:
            result = fallback
            cache_hit = True
        else:
            raise HTTPException(
                status_code=503,
                detail='추천 데이터를 지금 불러올 수 없어요. 잠시 후 다시 시도해 주세요.',
            ) from exc

    # 실측값은 보관하지 않고 응답할 때마다 붙인다. 방금 검수한 '안 맞음'이 늦게 보이면 안 된다.
    result = await asyncio.to_thread(attach_field_checks, copy.deepcopy(result))

    places = result.get('추천_관광지') or []
    has_support = bool(result.get('장애인콜택시'))
    if result.get('지역_후보'):
        coverage = 'ambiguous'  # 같은 이름의 시군구가 여러 곳
    elif not result.get('교통거점') and not places and not has_support:
        coverage = 'not_found'  # 지오코딩 실패 또는 확보 정보 없음
    elif not places:
        coverage = 'empty'  # 장소는 없지만 이동지원·날씨는 안내 가능
    elif places[0].get('목적지상태') == 'verified':
        # 입력한 목적지 자체를 찾아낸 경우다. 결과가 1건이어도 부족한 것이 아니다.
        coverage = 'ok'
    elif len(places) < 2:
        coverage = 'partial'
    else:
        coverage = 'ok'

    return {
        'data': result,
        'meta': {
            'mode': 'live',
            'updatedAt': datetime.now(timezone.utc).isoformat(),
            'source': '한국관광공사 무장애 여행정보 및 연결 데이터',
            'coverage': coverage,
            'placeCount': len(places),
            'details': clean_details,
            'cached': cache_hit,
        },
    }


@app.get('/api/v1/report-locations/search')
async def search_report_locations(
    request: Request,
    query: str = Query(..., min_length=2, max_length=80),
) -> dict[str, list[dict[str, str]]]:
    """제보 위치 찾기용 카카오 장소 검색.

    키는 서버에서만 사용한다. 사용자가 고른 결과를 제보 양식에 넣기 전까지는
    검색어·좌표를 저장하지 않는다.
    """
    await _enforce_rate_limit(request)
    clean_query = query.strip()
    if len(clean_query) < 2:
        raise HTTPException(status_code=422, detail='장소명 또는 주소를 두 글자 이상 입력해 주세요.')

    try:
        _ensure_backend_config()
        from apis import kakao_search
        hits = await asyncio.wait_for(
            asyncio.to_thread(kakao_search, clean_query, 5),
            timeout=7,
        )
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=504, detail='지도 검색 응답이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.') from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail='지금은 지도 검색을 사용할 수 없어요. 주소를 직접 입력해 주세요.') from exc

    return {
        'data': [
            {
                'name': str(hit.get('name') or '').strip(),
                'address': str(hit.get('addr') or '').strip(),
                'x': str(hit.get('x') or '').strip(),
                'y': str(hit.get('y') or '').strip(),
            }
            for hit in hits
            if str(hit.get('name') or '').strip() and str(hit.get('addr') or '').strip()
        ]
    }


@app.post('/api/v1/reports')
async def create_report(
    request: Request,
    placeName: str = Form(..., max_length=100),
    address: str = Form(..., max_length=200),
    needs: str = Form(..., max_length=120),
    facilities: str = Form(..., max_length=200),
    note: str = Form('', max_length=400),
    photos: list[UploadFile] = File(default=[]),
) -> dict[str, Any]:
    """공공데이터에 없는 무장애 정보를 사진과 함께 접수한다."""
    await _enforce_limit(
        request,
        _report_times,
        REPORT_LIMIT_WINDOW_SECONDS,
        REPORT_LIMIT_REQUESTS,
        '짧은 시간에 제보가 많았어요. 한 시간 뒤에 다시 보낼 수 있어요.',
    )

    payloads: list[tuple[str, bytes]] = []
    for upload in photos[:4]:
        blob = await upload.read()
        if blob:
            payloads.append((upload.filename or '', blob))
        await upload.close()

    try:
        record = build_report(
            place_name=placeName,
            address=address,
            needs=needs,
            facilities=facilities,
            note=note,
            photos=payloads,
        )
    except ReportError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        saved = await asyncio.wait_for(asyncio.to_thread(save_report, record), timeout=40)
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=504, detail='제보 저장이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.') from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail='지금은 제보를 받을 수 없어요. 잠시 후 다시 시도해 주세요.') from exc

    return {
        'data': {
            'receiptNo': saved['receiptNo'],
            'status': saved['status'],
            'photosSubmitted': saved['photosSubmitted'],
            'photosStored': saved['photosStored'],
        },
        'meta': {
            'message': '제보를 받았어요. 확인 후 지도에 반영해요.',
            'receivedAt': datetime.now(timezone.utc).isoformat(),
        },
    }


@app.get('/api/v1/reports/{receipt_no}')
async def read_report(
    request: Request,
    receipt_no: str,
) -> dict[str, Any]:
    """접수 번호로 검수 상태를 조회한다."""
    await _enforce_rate_limit(request)
    key = receipt_no.strip().upper()
    if not re.fullmatch(r'CR-\d{6}-[0-9A-F]{6}', key):
        raise HTTPException(status_code=422, detail='접수 번호 형식이 올바르지 않아요.')

    found = await asyncio.to_thread(find_report, key)
    if not found:
        raise HTTPException(status_code=404, detail='해당 접수 번호를 찾지 못했어요.')
    return {'data': found}


@app.post('/api/v1/usage', status_code=204)
async def count_usage(request: Request, body: UsageBody) -> Response:
    """웹 이용 단계를 하루 합계에 1을 더한다. 누가 했는지는 남기지 않는다."""
    await _enforce_limit(request, _usage_times, RATE_LIMIT_WINDOW_SECONDS, RATE_LIMIT_REQUESTS, '요청이 너무 많아요.')
    try:
        await asyncio.wait_for(asyncio.to_thread(add_usage, body.event, body.source), timeout=10)
    except Exception as exc:
        raise HTTPException(status_code=503, detail='지금은 기록하지 못했어요.') from exc
    return Response(status_code=204)


@app.get('/api/v1/places')
async def read_places(
    request: Request,
    city: str = Query(..., max_length=20),
    category: str = Query('관광지', max_length=20),
) -> Response:
    """시도와 종류로 고른 장소 목록. 휠체어 치수 같은 개인 조건은 받지 않는다."""
    await _enforce_rate_limit(request)
    if city not in place_pages.SIDO_BY_SLUG or category not in place_pages.CATEGORY_ORDER:
        raise HTTPException(status_code=422, detail='지역이나 종류가 올바르지 않아요.')
    try:
        data = await asyncio.to_thread(place_pages.list_places, city, category)
    except Exception as exc:
        raise HTTPException(status_code=503, detail='지금은 장소를 불러오지 못했어요.') from exc
    return JSONResponse({'data': data}, headers={'Cache-Control': 'public, max-age=600'})


@app.get('/api/v1/measurement-standard')
def measurement_standard() -> dict[str, Any]:
    """현장에서 무엇을 어떤 단위로 재는지 공개한다. 다른 기관도 같은 기준을 쓸 수 있다."""
    return {'data': STANDARD}


@app.get('/api/v1/report-program')
def report_program() -> dict[str, Any]:
    """제보 리워드 금액과 조건. 0원이면 리워드를 운영하지 않는다."""
    return {'data': rewards.program()}


@app.post('/api/v1/field-checks')
async def create_field_check(
    request: Request,
    placeName: str = Form(..., max_length=100),
    address: str = Form(..., max_length=200),
    contributor: str = Form(..., max_length=20),
    checkedOn: str = Form(..., max_length=10),
    measurements: str = Form(..., max_length=4000),
    contentId: str = Form('', max_length=20),
    note: str = Form('', max_length=400),
    reporterKey: str = Form('', max_length=40),
    photos: list[UploadFile] = File(default=[]),
) -> dict[str, Any]:
    """현장에서 직접 잰 값을 접수한다. 검수 전에는 공개하지 않는다."""
    # 로그인은 선택이다. 연결한 사람만 나중에 기여 내역을 이어 볼 수 있게 userKey를 남긴다.
    user_key = None
    if request.headers.get('Authorization'):
        user_key, _ = await _authenticated_user(request)
    await _enforce_limit(
        request, _report_times, REPORT_LIMIT_WINDOW_SECONDS, REPORT_LIMIT_REQUESTS,
        '짧은 시간에 제보가 많았어요. 한 시간 뒤에 다시 보낼 수 있어요.',
    )
    payloads: list[tuple[str, bytes]] = []
    for upload in photos[:4]:
        blob = await upload.read()
        if blob:
            payloads.append((upload.filename or '', blob))
        await upload.close()
    try:
        record = build_field_check(
            place_name=placeName, address=address, content_id=contentId, contributor=contributor,
            checked_on=checkedOn, measurements=measurements, note=note, photos=payloads, user_key=user_key,
            reporter_key=reporterKey,
        )
    except (ReportError, MeasurementError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        saved = await asyncio.wait_for(asyncio.to_thread(save_field_check, record), timeout=40)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail='지금은 저장하지 못했어요. 적은 내용은 그대로 있으니 잠시 후 다시 보내 주세요.',
        ) from exc
    return {'data': saved}


@app.get('/api/v1/field-checks/{receipt_no}')
async def read_field_check(request: Request, receipt_no: str) -> dict[str, Any]:
    await _enforce_rate_limit(request)
    key = receipt_no.strip().upper()
    if not re.fullmatch(r'CF-\d{6}-[0-9A-F]{6}', key):
        raise HTTPException(status_code=422, detail='접수 번호 형식이 올바르지 않아요.')
    try:
        found = await asyncio.to_thread(find_field_check, key)
    except Exception as exc:
        raise HTTPException(status_code=503, detail='지금은 접수 상태를 확인하지 못했어요.') from exc
    if not found:
        raise HTTPException(status_code=404, detail='해당 접수 번호를 찾지 못했어요.')
    return {'data': found}
