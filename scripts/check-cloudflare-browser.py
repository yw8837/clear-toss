"""Built UI + live API smoke test, with isolated headless Chrome.

Serve only the built frontend through route interception under its real Toss
origin. Cloudflare API requests are NOT intercepted: browser CORS is exercised.
No login, saved-trip mutation, report submission, or production UI upload.
"""
from __future__ import annotations

import argparse
import mimetypes
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", default=".wrangler/verified-dist")
    args = parser.parse_args()
    dist = Path(args.dist).resolve()
    if not (dist / "index.html").is_file():
        raise RuntimeError("Build the frontend and supply its dist directory")
    origin = "https://clearroute.web.tossmini.com"
    api = "https://clearroute-api.bsfire1237.workers.dev"

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            context = browser.new_context(viewport={"width": 390, "height": 844})

            def static_asset(route):
                path = (dist / unquote(urlsplit(route.request.url).path).lstrip("/")).resolve()
                if not path.is_relative_to(dist):
                    route.abort()
                    return
                if not path.is_file():
                    path = dist / "index.html"
                mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                if path.suffix == ".js":
                    mime = "application/javascript"
                route.fulfill(status=200, content_type=mime, body=path.read_bytes())

            context.route(f"{origin}/**", static_asset)
            page = context.new_page()
            page.goto(f"{origin}/check", wait_until="networkidle")
            field = page.locator("#region-input")
            expect(field).to_be_visible(timeout=15_000)
            field.fill("국립중앙박물관")
            with page.expect_response(lambda response: response.url.startswith(f"{api}/api/v1/report-locations/search"), timeout=40_000) as searched:
                page.get_by_role("button", name="찾기", exact=True).click()
            assert searched.value.status == 200
            results = page.get_by_role("list", name="가실 곳 검색 결과")
            expect(results).to_be_visible(timeout=10_000)
            result_count = results.get_by_role("button").count()
            assert result_count > 0
            results.get_by_role("button").first.click()
            expect(field).to_have_value("국립중앙박물관")
            with page.expect_response(lambda response: response.url.startswith(f"{api}/api/v1/trips/recommend"), timeout=45_000) as recommended:
                page.locator("button.main-cta").click()
            assert recommended.value.status == 200
            expect(page.locator(".results")).to_be_visible(timeout=10_000)
            assert "Failed to fetch" not in page.locator("body").inner_text()
            page.screenshot(path=str(dist.parent / "cloudflare-search-verified.png"), full_page=True)
            print(f"PASS: built UI /check -> live search ({result_count} results) -> choose place -> live recommendation; browser CORS passed")
            context.close()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
