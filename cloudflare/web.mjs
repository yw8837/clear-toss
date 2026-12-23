// 웹 주소에서 장소·지역 페이지와 사이트맵을 함께 보여준다. 글은 API 서버가 만든다.
// 여기로 오는 경로는 wrangler.web.jsonc의 run_worker_first에 적은 것뿐이고, 나머지는 화면 파일이 답한다.
const PAGES = /^\/((en\/)?(embed\/)?place\/\d{1,20}|place\/\d{1,20}\/manage|report(\/[a-z]+)?|region(\/[^/]+\/[^/]+)?|en\/region(\/[a-z]+)?|sitemap\.xml|robots\.txt|terms|privacy)$/;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (!PAGES.test(url.pathname)) return env.ASSETS.fetch(request);
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return new Response(null, { status: 405, headers: { Allow: 'GET, HEAD' } });
    }
    return env.API.fetch(request);
  },
};
