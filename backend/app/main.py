"""클리어루트의 독립 REST API.
기존 MCP 추천 엔진을 보존하면서 WebView·일반 웹·다른 AI가 모두 사용할 수 있는 HTTP 경계를 제공한다.
"""
from __future__ import annotations

import asyncio
import os
import sys
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware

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
origins = [item.strip() for item in os.getenv('CORS_ALLOW_ORIGINS', '').split(',') if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=['GET'],
    allow_headers=['Accept', 'Content-Type'],
)

ALLOWED_NEEDS = frozenset({'휠체어', '영유아', '임산부', '고령'})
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
_request_times: dict[str, deque[float]] = defaultdict(deque)
_rate_limit_lock = asyncio.Lock()


@app.middleware('http')
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'no-referrer')
    response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
    if request.url.path.startswith('/api/'):
        response.headers.setdefault('Cache-Control', 'no-store')
    return response


async def _enforce_rate_limit(request: Request) -> None:
    client_key = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    async with _rate_limit_lock:
        timestamps = _request_times[client_key]
        while timestamps and now - timestamps[0] >= RATE_LIMIT_WINDOW_SECONDS:
            timestamps.popleft()
        if len(timestamps) >= RATE_LIMIT_REQUESTS:
            retry_after = max(1, int(RATE_LIMIT_WINDOW_SECONDS - (now - timestamps[0])))
            raise HTTPException(
                status_code=429,
                detail='요청이 너무 많아요. 잠시 후 다시 시도해 주세요.',
                headers={'Retry-After': str(retry_after)},
            )
        timestamps.append(now)


def _ensure_backend_config() -> None:
    missing = []
    for name in REQUIRED_SECRET_NAMES:
        value = os.getenv(name, '').strip()
        normalized = value.lower()
        if not value or any(marker in normalized for marker in PLACEHOLDER_SECRET_MARKERS):
            missing.append(name)
    if missing:
        raise RuntimeError('backend secrets are not configured')


def _run_recommendation(region: str, needs: str, date: str, origin: str) -> dict[str, Any]:
    try:
        _ensure_backend_config()
        from server import _recommend  # 기존 검증·동선 엔진을 직접 재사용
        return _recommend(region, needs, date, origin)
    except Exception as exc:  # 내부 키·외부 API 상세는 클라이언트에 노출하지 않는다.
        raise RuntimeError('recommendation engine unavailable') from exc


@app.get('/healthz')
def healthz() -> dict[str, str]:
    return {'status': 'ok', 'service': 'clearroute-api'}


@app.get('/api/v1/trips/recommend')
async def recommend(
    request: Request,
    region: str = Query(..., min_length=1, max_length=80),
    needs: str = Query(..., min_length=1, max_length=30),
    date: str = Query('', pattern=r'^$|^\d{8}$'),
    origin: str = Query('', max_length=120),
) -> dict[str, Any]:
    await _enforce_rate_limit(request)
    clean_region = region.strip()
    clean_needs = needs.strip()
    clean_origin = origin.strip()
    if not clean_region:
        raise HTTPException(status_code=422, detail='지역을 입력해 주세요.')
    if clean_needs not in ALLOWED_NEEDS:
        raise HTTPException(status_code=422, detail='지원하지 않는 여행 조건입니다.')

    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_run_recommendation, clean_region, clean_needs, date, clean_origin),
            timeout=45,
        )
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=504, detail='추천 데이터 응답이 늦어지고 있어요. 잠시 후 다시 시도해 주세요.') from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail='추천 데이터를 지금 불러올 수 없어요. 잠시 후 다시 시도해 주세요.') from exc

    return {
        'data': result,
        'meta': {
            'mode': 'live',
            'updatedAt': datetime.now(timezone.utc).isoformat(),
            'source': '한국관광공사 무장애 여행정보 및 연결 데이터',
        },
    }
