"""클리어루트의 독립 REST API.
기존 MCP 추천 엔진을 보존하면서 WebView·일반 웹·다른 AI가 모두 사용할 수 있는 HTTP 경계를 제공한다.
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

LEGACY_DIR = Path(__file__).resolve().parents[1] / 'legacy'
sys.path.insert(0, str(LEGACY_DIR))

app = FastAPI(title='ClearRoute API', version='1.0.0', docs_url='/docs', redoc_url=None)
origins = [item.strip() for item in os.getenv('CORS_ALLOW_ORIGINS', 'http://localhost:5173').split(',') if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=['GET'],
    allow_headers=['Accept', 'Content-Type'],
)


def _run_recommendation(region: str, needs: str, date: str, origin: str) -> dict[str, Any]:
    try:
        from server import _recommend  # 기존 검증·동선 엔진을 직접 재사용
        return _recommend(region, needs, date, origin)
    except Exception as exc:  # 내부 키·외부 API 상세는 클라이언트에 노출하지 않는다.
        raise RuntimeError('recommendation engine unavailable') from exc


@app.get('/healthz')
def healthz() -> dict[str, str]:
    return {'status': 'ok', 'service': 'clearroute-api'}


@app.get('/api/v1/trips/recommend')
async def recommend(
    region: str = Query(..., min_length=1, max_length=80),
    needs: str = Query('', max_length=30),
    date: str = Query('', pattern=r'^$|^\d{8}$'),
    origin: str = Query('', max_length=120),
) -> dict[str, Any]:
    try:
        result = await asyncio.to_thread(_run_recommendation, region.strip(), needs.strip(), date, origin.strip())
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