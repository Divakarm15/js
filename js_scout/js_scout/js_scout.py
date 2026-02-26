#!/usr/bin/env python3
"""
JS Scout - Automated JavaScript Discovery and Analysis Tool
Production-ready CLI for web application JavaScript reconnaissance
"""

import argparse
import asyncio
import json
import logging
import sys
import time
from pathlib import Path

from utils.logger import setup_logger
from utils.target import normalize_target, create_output_dirs
from crawler.gau_crawler import GauCrawler
from crawler.katana_crawler import KatanaCrawler
from crawler.playwright_crawler import PlaywrightCrawler
from downloader.js_downloader import JSDownloader
from analyzer.js_analyzer import JSAnalyzer
from reporter.report_generator import ReportGenerator


def parse_args():
    parser = argparse.ArgumentParser(
        description="JS Scout - JavaScript Discovery and Analysis Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python js_scout.py --target target.com
  python js_scout.py --target https://target.com/app --deep --headless
  python js_scout.py --target target.com --rate-limit 5 --output results/
        """
    )
    parser.add_argument("--target", required=True, help="Target domain or URL")
    parser.add_argument("--output", default="output/", help="Output directory (default: output/)")
    parser.add_argument("--deep", action="store_true", help="Aggressive crawling mode")
    parser.add_argument("--headless", action="store_true", help="Enable Playwright headless browser")
    parser.add_argument("--rate-limit", type=float, default=10.0, metavar="RPS",
                        help="Max requests per second (default: 10)")
    parser.add_argument("--timeout", type=int, default=30, help="Request timeout in seconds (default: 30)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    parser.add_argument("--no-gau", action="store_true", help="Skip gau crawling")
    parser.add_argument("--no-katana", action="store_true", help="Skip katana crawling")
    return parser.parse_args()


async def run_scan(args):
    # Setup
    logger = setup_logger("js_scout", args.verbose)
    logger.info(f"[*] JS Scout starting - target: {args.target}")

    # Normalize target and create dirs
    target_name, base_url = normalize_target(args.target)
    dirs = create_output_dirs(args.output, target_name)

    logger.info(f"[*] Target: {base_url}")
    logger.info(f"[*] Output: {dirs['root']}")

    start_time = time.time()
    all_js_urls = set()

    # Phase 1: Crawl with gau
    if not args.no_gau:
        logger.info("[*] Phase 1: GAU crawling (Wayback, CommonCrawl, OTX)...")
        try:
            gau = GauCrawler(target_name, logger)
            gau_urls = await gau.crawl()
            js_from_gau = {u for u in gau_urls if u.endswith('.js') or '.js?' in u}
            all_js_urls.update(js_from_gau)
            logger.info(f"    [+] GAU found {len(gau_urls)} URLs, {len(js_from_gau)} JS files")
        except Exception as e:
            logger.warning(f"    [!] GAU failed: {e}")

    # Phase 2: Crawl with katana
    if not args.no_katana:
        logger.info("[*] Phase 2: Katana crawling...")
        try:
            katana = KatanaCrawler(base_url, logger, deep=args.deep)
            katana_urls = await katana.crawl()
            js_from_katana = {u for u in katana_urls if u.endswith('.js') or '.js?' in u}
            all_js_urls.update(js_from_katana)
            logger.info(f"    [+] Katana found {len(katana_urls)} URLs, {len(js_from_katana)} JS files")
        except Exception as e:
            logger.warning(f"    [!] Katana failed: {e}")

    # Phase 3: Playwright dynamic discovery
    if args.headless:
        logger.info("[*] Phase 3: Playwright dynamic JS discovery...")
        try:
            pw = PlaywrightCrawler(base_url, logger, deep=args.deep, rate_limit=args.rate_limit)
            pw_urls = await pw.crawl()
            all_js_urls.update(pw_urls)
            logger.info(f"    [+] Playwright found {len(pw_urls)} JS files")
        except Exception as e:
            logger.warning(f"    [!] Playwright failed: {e}")

    # Fallback: direct page scrape if nothing found
    if not all_js_urls:
        logger.info("[*] Fallback: Direct page scrape for JS links...")
        try:
            from crawler.direct_scraper import DirectScraper
            scraper = DirectScraper(base_url, logger, timeout=args.timeout)
            scraped = await scraper.scrape()
            all_js_urls.update(scraped)
            logger.info(f"    [+] Direct scrape found {len(scraped)} JS files")
        except Exception as e:
            logger.warning(f"    [!] Direct scrape failed: {e}")

    logger.info(f"[*] Total unique JS URLs discovered: {len(all_js_urls)}")

    # Phase 4: Download JS files
    logger.info("[*] Phase 4: Downloading JavaScript files...")
    downloader = JSDownloader(
        js_urls=list(all_js_urls),
        js_dir=dirs['js'],
        metadata_dir=dirs['metadata'],
        logger=logger,
        rate_limit=args.rate_limit,
        timeout=args.timeout
    )
    download_results = await downloader.download_all()
    logger.info(f"    [+] Downloaded {download_results['downloaded']} files, "
                f"{download_results['duplicates']} duplicates skipped")

    # Phase 5: Analyze JS files
    logger.info("[*] Phase 5: Analyzing JavaScript files...")
    analyzer = JSAnalyzer(
        js_dir=dirs['js'],
        analysis_dir=dirs['analysis'],
        metadata_dir=dirs['metadata'],
        logger=logger
    )
    analysis_results = analyzer.analyze_all()
    logger.info(f"    [+] Found {len(analysis_results['endpoints'])} endpoints, "
                f"{len(analysis_results['secrets'])} potential secrets, "
                f"{len(analysis_results['keywords'])} keyword matches")

    # Phase 6: Generate reports
    logger.info("[*] Phase 6: Generating reports...")
    reporter = ReportGenerator(
        target=target_name,
        base_url=base_url,
        dirs=dirs,
        download_results=download_results,
        analysis_results=analysis_results,
        logger=logger,
        scan_duration=time.time() - start_time
    )
    reporter.generate_all()

    elapsed = time.time() - start_time
    logger.info(f"[+] Scan complete in {elapsed:.1f}s")
    logger.info(f"[+] Results saved to: {dirs['root']}")
    logger.info(f"[+] Final report: {dirs['findings']}/{target_name}-final.txt")


def main():
    args = parse_args()
    try:
        asyncio.run(run_scan(args))
    except KeyboardInterrupt:
        print("\n[!] Scan interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"[!] Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
