# 클리어루트 독립 API

이 서비스는 기존 `legacy/`의 공공데이터 기반 추천 엔진을 REST API로 노출합니다. 앱인토스는 물론, 일반 React 웹·다른 웹뷰·모바일 클라이언트에서도 동일한 API를 사용할 수 있습니다.

## 로컬 실행

```bash
cd backend
python -m venv .venv
. .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env  # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload --port 8080
```

`GET /healthz`는 상태를 확인하고, `GET /api/v1/trips/recommend?region=강릉&needs=휠체어`는 코스를 반환합니다. 운영에서는 `CORS_ALLOW_ORIGINS`에 실제 프런트엔드 도메인만 쉼표로 설정하세요.

> API 키와 Supabase 비밀번호는 오직 서버 환경변수로만 주입합니다. 클라이언트 번들·Git 저장소·문서에 넣지 않습니다.