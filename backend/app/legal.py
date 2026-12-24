"""토스 로그인 등록과 이용자 고지를 위한 공개 법적 문서."""

from __future__ import annotations

from html import escape

from fastapi import APIRouter
from fastapi.responses import HTMLResponse


router = APIRouter(include_in_schema=False)

EFFECTIVE_DATE = "2026년 8월 25일"
OPERATOR_NAME = "열매스튜디오"
BUSINESS_NUMBER = "665-38-01736"
CONTACT_EMAIL = "bsfire1234@gmail.com"


def _document_page(title: str, summary: str, sections: tuple[tuple[str, str], ...]) -> HTMLResponse:
    section_html = "".join(
        f'<section><h2>{escape(heading)}</h2>{body}</section>' for heading, body in sections
    )
    html = f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="color-scheme" content="light" />
  <title>{escape(title)}</title>
  <style>
    :root {{ color: #191f28; background: #f7f9fb; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; line-height: 1.7; word-break: keep-all; }}
    main {{ width: min(100% - 32px, 760px); margin: 0 auto; padding: 48px 0 72px; }}
    header {{ margin-bottom: 36px; }}
    h1 {{ margin: 0 0 12px; font-size: clamp(28px, 6vw, 40px); line-height: 1.25; letter-spacing: -0.04em; }}
    h2 {{ margin: 0 0 12px; font-size: 20px; line-height: 1.4; letter-spacing: -0.02em; }}
    p, li {{ color: #4e5968; }}
    p {{ margin: 0 0 12px; }}
    ul {{ margin: 0; padding-left: 22px; }}
    section {{ padding: 24px 0; border-top: 1px solid #e5e8eb; }}
    .summary {{ max-width: 620px; font-size: 17px; }}
    .meta {{ margin-top: 16px; color: #4e5968; font-size: 14px; }}
    .notice {{ padding: 16px 18px; border-radius: 14px; background: #e8f3ff; color: #1b64da; }}
    a {{ color: #1b64da; }}
    nav {{ display: flex; gap: 16px; margin-top: 28px; }}
    @media (max-width: 480px) {{ main {{ width: min(100% - 24px, 760px); padding-top: 32px; }} }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>{escape(title)}</h1>
      <p class="summary">{escape(summary)}</p>
      <p class="meta">시행일: {EFFECTIVE_DATE}</p>
      <nav aria-label="법적 문서">
        <a href="/terms">이용약관</a>
        <a href="/privacy">개인정보 처리방침</a>
      </nav>
    </header>
    {section_html}
  </main>
</body>
</html>"""
    return HTMLResponse(html)


@router.get("/terms", response_class=HTMLResponse)
def terms_page() -> HTMLResponse:
    return _document_page(
        "클리어루트 서비스 이용약관",
        "클리어루트가 제공하는 무장애 여행 정보와 계정 저장 기능의 이용 조건을 안내합니다.",
        (
            (
                "1. 목적과 운영자",
                f"<p>이 약관은 {OPERATOR_NAME}(이하 ‘운영자’)가 앱인토스에서 제공하는 클리어루트와 웹에서 제공하는 같은 서비스인 스텝프리 트립(StepFree Trip)의 이용 조건을 정합니다.</p>"
                f"<p>사업자등록번호: {BUSINESS_NUMBER}<br />문의: <a href=\"mailto:{CONTACT_EMAIL}\">{CONTACT_EMAIL}</a></p>",
            ),
            (
                "2. 제공하는 서비스",
                "<p>클리어루트는 공공데이터와 이용자 제보를 바탕으로 여행지의 접근성, 날씨, 주변 시설과 이동 참고 정보를 제공합니다. 여행 저장, 외부 지도 연결, 공유와 정보 제보 기능을 포함할 수 있습니다.</p>"
                "<p class=\"notice\">제공되는 정보는 여행 계획을 돕는 참고 자료이며 현장의 실제 시설, 운영시간, 날씨와 교통 상황이 달라질 수 있습니다.</p>",
            ),
            (
                "3. 토스 로그인과 계정 연결",
                "<p>검색과 기본 정보 확인은 로그인 없이 이용할 수 있습니다. 계정 기반 저장과 기기 간 동기화가 필요한 경우 토스 로그인을 요청할 수 있습니다.</p>"
                "<p>토스 로그인 과정에서 토스가 필수 제공하는 이름은 클리어루트가 복호화하거나 이용·저장하지 않습니다. 클리어루트는 앱별 사용자 식별값인 userKey만 계정 연결에 사용합니다.</p>",
            ),
            (
                "4. 이용자의 의무",
                "<p>이용자는 타인의 권리를 침해하거나 허위·불법 정보를 제보해서는 안 됩니다. 사진을 제보할 때에는 불필요한 얼굴, 차량번호와 연락처 등 타인의 개인정보가 포함되지 않도록 주의해야 합니다.</p>",
            ),
            (
                "5. 광고와 외부 서비스",
                "<p>서비스 화면에는 앱인토스가 제공하는 광고가 표시될 수 있습니다. 외부 지도, 교통, 공공기관 사이트로 이동한 뒤의 서비스와 정보는 해당 제공자의 정책을 따릅니다.</p>",
            ),
            (
                "6. 서비스 변경과 중단",
                "<p>운영자는 데이터 제공기관의 장애, 점검, 보안 문제 또는 운영상 필요가 있을 때 서비스의 전부 또는 일부를 변경하거나 일시 중단할 수 있습니다. 중요한 변경은 앱 또는 등록된 공지 수단으로 안내합니다.</p>",
            ),
            (
                "7. 연결 해제와 데이터 처리",
                "<p>이용자가 토스에서 연결을 끊거나 약관 동의를 철회하면 클리어루트는 해당 userKey의 로그인 세션과 계정에 저장된 여행 정보를 삭제합니다. 법령상 보관 의무가 있는 자료는 해당 기간 동안 별도로 보관할 수 있습니다.</p>",
            ),
            (
                "8. 책임의 범위",
                "<p>운영자는 고의 또는 중대한 과실이 없는 한 공공데이터 지연, 외부 서비스 장애, 이용자의 판단이나 현장 상황 변화로 발생한 손해에 책임을 지지 않습니다. 운영자의 법적 책임을 부당하게 제한하는 조항은 관련 법령이 정한 범위에서만 적용됩니다.</p>",
            ),
            (
                "9. 약관 변경과 준거법",
                "<p>약관이 변경되면 시행일과 변경 내용을 서비스에서 안내합니다. 이 약관은 대한민국 법령을 따르며, 분쟁이 발생하면 관련 법령이 정한 절차와 관할에 따릅니다.</p>",
            ),
        ),
    )


@router.get("/privacy", response_class=HTMLResponse)
def privacy_page() -> HTMLResponse:
    return _document_page(
        "클리어루트 개인정보 처리방침",
        "클리어루트가 어떤 정보를 왜 처리하고 언제 삭제하는지 안내합니다.",
        (
            (
                "1. 개인정보 처리자",
                f"<p>적용 서비스: 앱인토스의 클리어루트, 웹의 스텝프리 트립(StepFree Trip)<br />처리자: {OPERATOR_NAME}<br />사업자등록번호: {BUSINESS_NUMBER}<br />개인정보 문의: <a href=\"mailto:{CONTACT_EMAIL}\">{CONTACT_EMAIL}</a></p>",
            ),
            (
                "2. 처리하는 정보",
                "<ul>"
                "<li>토스 로그인: 앱별 userKey, 로그인 세션 발급·만료 정보</li>"
                "<li>웹 이용 단계 합계: 날짜별 방문, 결과 보기, 저장, 제보 횟수와 들어온 길. 누가 이용했는지는 저장하지 않으며 휠체어 치수와 검색어는 이 집계에 넣지 않습니다</li>"
                "<li>여행 저장: 지역, 여행 조건, 날짜, 추천 결과, 날씨·장소 알림 설정</li>"
                "<li>정보 제보: 장소명, 주소·좌표, 시설 확인 내용, 설명, 선택적으로 첨부한 사진</li>"
                "<li>현장 측정 기록: 장소명, 주소, 측정값, 확인한 날짜, 방문자·시설 구분, 설명, 선택적으로 첨부한 사진. 같은 사람의 제보를 두 번 세지 않으려고 이 기기에서 만든 무작위 번호, 토스 계정을 연결한 상태에서 보내면 userKey</li>"
                "<li>서비스 보호: 접속 IP를 이용한 일시적 요청 횟수 제한과 서버 접속 기록</li>"
                "</ul>"
                "<p class=\"notice\">토스 로그인 필수 항목인 이름은 암호화된 상태로 서버에 전달될 수 있지만, 클리어루트는 이름을 복호화·이용·저장하지 않고 해당 응답에서 즉시 폐기합니다. 토스 AccessToken도 userKey 확인에만 일시 사용하고 저장하지 않습니다.</p>",
            ),
            (
                "3. 처리 목적",
                "<p>userKey와 세션은 계정 연결, 저장 여행 동기화와 연결 해제 처리에 사용합니다. 여행 조건과 저장 결과는 이용자가 다시 확인할 수 있도록 보관합니다. 제보 정보는 접근성 정보 확인과 서비스 개선에 사용하고, 접속 기록은 오류 대응과 부정 이용 방지에 사용합니다.</p>",
            ),
            (
                "4. 보유 기간과 파기",
                "<ul>"
                "<li>이름과 토스 AccessToken: 저장하지 않고 userKey 확인 직후 폐기</li>"
                "<li>로그인 세션: 발급 후 최대 90일 또는 로그아웃·연결 해제 시까지</li>"
                "<li>userKey와 저장 여행: 토스 연결 해제, 약관 철회, 토스 탈퇴 또는 이용자 삭제 요청 시까지</li>"
                "<li>메모리의 요청 횟수 기록: 최대 1시간</li>"
                "<li>정보 제보: 검수와 정보 제공 목적 달성 시까지. 법령상 보존 의무가 있으면 해당 기간까지</li>"
                "<li>현장 측정 기록: 정보 제공 목적 달성 시까지. 토스 연결을 해제하면 기록에서 userKey를 지웁니다</li>"
                "</ul>"
                "<p>보유 기간이 끝난 정보는 복구하기 어렵도록 삭제합니다.</p>",
            ),
            (
                "5. 처리위탁과 국외 이전",
                "<p>서비스 운영을 위해 Railway Corporation의 클라우드 서버를 이용합니다. 앱 서버는 네덜란드 Amsterdam 리전에서 동작하며, 로그인 요청 시 암호화된 이름과 userKey가 네트워크를 통해 일시 처리될 수 있습니다.</p>"
                "<ul>"
                "<li>이전 국가·수탁자: 네덜란드, Railway Corporation</li>"
                "<li>연락처: <a href=\"mailto:privacy@railway.com\">privacy@railway.com</a></li>"
                "<li>이전 시기·방법: 서비스 이용 시 암호화 통신으로 전송</li>"
                "<li>목적: 앱 서버 운영, 로그인 처리와 보안</li>"
                "<li>기간: 서비스 제공에 필요한 기간. 이름과 AccessToken은 즉시 폐기</li>"
                "</ul>"
                "<p>계정과 저장 데이터의 데이터베이스 운영에는 Supabase의 대한민국 리전을 사용합니다.</p>",
            ),
            (
                "6. 제3자 제공과 광고",
                "<p>운영자는 이용자의 동의 또는 법령상 근거 없이 개인정보를 제3자에게 판매하거나 제공하지 않습니다. 토스 로그인 정보 제공과 앱인토스 광고 처리에는 토스가 사용자에게 고지한 별도 동의 및 정책이 적용됩니다.</p>",
            ),
            (
                "7. 이용자의 권리",
                f"<p>이용자는 개인정보의 열람, 정정, 삭제와 처리정지를 요청할 수 있습니다. 토스 앱에서 클리어루트 연결을 해제하거나 <a href=\"mailto:{CONTACT_EMAIL}\">{CONTACT_EMAIL}</a>로 요청할 수 있습니다.</p>",
            ),
            (
                "8. 안전성 확보 조치",
                "<p>운영자는 HTTPS와 mTLS 통신, 서버 비밀정보 분리, 최소 권한, 요청 횟수 제한, 세션 만료와 연결 해제 콜백을 적용합니다. 인증서와 토큰은 앱 번들에 포함하지 않습니다.</p>",
            ),
            (
                "9. 방침 변경",
                "<p>이 방침이 변경되면 시행일과 주요 변경 사항을 서비스에서 안내합니다.</p>",
            ),
        ),
    )
