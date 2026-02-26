"""
Playwright-based headless browser crawler for dynamic JavaScript discovery.
Intercepts network requests to capture all loaded JS files.
"""

import asyncio
import re
from typing import Set
from urllib.parse import urljoin, urlparse


class PlaywrightCrawler:
    """Uses Playwright to load pages and intercept JS network requests."""

    def __init__(self, base_url: str, logger, deep: bool = False, rate_limit: float = 5.0):
        self.base_url = base_url
        self.logger = logger
        self.deep = deep
        self.rate_limit = rate_limit
        self.delay = 1.0 / max(rate_limit, 0.1)
        self.base_domain = urlparse(base_url).netloc

    async def crawl(self) -> Set[str]:
        """Launch browser, crawl pages, intercept JS requests."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            self.logger.warning("    [!] playwright not installed - run: pip install playwright && playwright install chromium")
            return set()

        js_urls = set()
        visited_pages = set()
        pages_to_visit = [self.base_url]

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ]
            )

            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                           "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                ignore_https_errors=True,
            )

            # Intercept all network requests
            async def handle_request(request):
                url = request.url
                if self._is_js_url(url):
                    js_urls.add(url)

            context.on("request", handle_request)

            max_pages = 30 if self.deep else 10

            while pages_to_visit and len(visited_pages) < max_pages:
                url = pages_to_visit.pop(0)
                if url in visited_pages:
                    continue
                visited_pages.add(url)

                try:
                    self.logger.debug(f"    [*] Playwright visiting: {url}")
                    page = await context.new_page()

                    # Capture JS from page source
                    page.on("response", lambda r: asyncio.ensure_future(
                        self._handle_response(r, js_urls)
                    ))

                    await page.goto(url, wait_until="networkidle", timeout=30000)
                    await asyncio.sleep(2)  # Let dynamic content load

                    # Extract inline script sources and linked JS
                    new_js = await page.evaluate("""
                        () => {
                            const scripts = Array.from(document.querySelectorAll('script[src]'));
                            return scripts.map(s => s.src).filter(s => s);
                        }
                    """)
                    for js_url in new_js:
                        if js_url:
                            js_urls.add(js_url)

                    # Find new page links if deep crawling
                    if self.deep:
                        links = await page.evaluate("""
                            () => Array.from(document.querySelectorAll('a[href]'))
                                      .map(a => a.href)
                                      .filter(h => h.startsWith('http'))
                        """)
                        for link in links:
                            if self._same_domain(link) and link not in visited_pages:
                                pages_to_visit.append(link)

                    await page.close()
                    await asyncio.sleep(self.delay)

                except Exception as e:
                    self.logger.debug(f"    [!] Playwright page error {url}: {e}")
                    try:
                        await page.close()
                    except:
                        pass

            await browser.close()

        return js_urls

    async def _handle_response(self, response, js_urls: Set[str]):
        """Capture JS responses."""
        try:
            url = response.url
            content_type = response.headers.get("content-type", "")
            if "javascript" in content_type or self._is_js_url(url):
                js_urls.add(url)
        except:
            pass

    def _is_js_url(self, url: str) -> bool:
        """Check if URL points to a JavaScript file."""
        clean = url.split('?')[0].split('#')[0]
        return clean.endswith('.js') or '.js?' in url

    def _same_domain(self, url: str) -> bool:
        """Check if URL belongs to same domain."""
        try:
            return urlparse(url).netloc == self.base_domain
        except:
            return False
