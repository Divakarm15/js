# JS Scout 🔍

**Production-ready automated JavaScript discovery and analysis tool for web application security research.**

JS Scout crawls a target web application, downloads all JavaScript files, and analyzes them for:
- API endpoints
- Hardcoded secrets and credentials
- Interesting development/debug keywords
- External URL references

---

## Requirements

- Python 3.10+
- Optional external tools (see below)

## Installation

```bash
# Clone or extract the project
cd js_scout/

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers (only needed for --headless mode)
playwright install chromium

# Optional: Install external crawlers for better coverage
# gau (passive URL discovery)
go install github.com/lc/gau/v2/cmd/gau@latest

# katana (active crawler)
go install github.com/projectdiscovery/katana/cmd/katana@latest

# OR hakrawler (alternative active crawler)
go install github.com/hakluke/hakrawler@latest
```

---

## Usage

```bash
# Basic scan
python js_scout.py --target target.com

# With headless browser (captures dynamically loaded JS)
python js_scout.py --target target.com --headless

# Aggressive deep scan
python js_scout.py --target target.com --deep --headless --rate-limit 5

# Custom output directory
python js_scout.py --target https://app.example.com/dashboard --output /tmp/scans/

# Verbose output
python js_scout.py --target target.com -v
```

### CLI Flags

| Flag | Description | Default |
|------|-------------|---------|
| `--target` | Target domain or URL (required) | — |
| `--output` | Output directory | `output/` |
| `--deep` | Aggressive crawling (more depth, more requests) | off |
| `--headless` | Enable Playwright browser for dynamic JS | off |
| `--rate-limit` | Max requests per second | 10 |
| `--timeout` | Request timeout in seconds | 30 |
| `--no-gau` | Skip gau passive crawling | off |
| `--no-katana` | Skip katana/hakrawler crawling | off |
| `-v / --verbose` | Verbose debug logging | off |

---

## Output Structure

```
output/
└── target.com/
    ├── js/                          # All downloaded JavaScript files
    │   ├── app.bundle.js
    │   ├── vendor.js
    │   └── chunk-abc123.js
    ├── analysis/
    │   ├── endpoints.txt            # Discovered API endpoints
    │   ├── secrets.txt              # Detected secrets/credentials
    │   ├── urls.txt                 # All extracted URLs
    │   └── keywords.txt             # Interesting keyword matches
    ├── findings/
    │   └── target_com-final.txt    # Comprehensive final report
    ├── metadata/
    │   ├── hashes.json              # SHA256 → filename mapping
    │   └── js-map.json              # URL → file metadata mapping
    └── summary.json                 # Machine-readable scan summary
```

---

## How It Works

### Phase 1: Passive URL Discovery (gau)
Uses `gau` to query Wayback Machine, CommonCrawl, and AlienVault OTX for historical URLs related to the target domain.

### Phase 2: Active Crawling (katana/hakrawler)
Actively crawls the target website to discover live JS files. Uses `katana` if available, falls back to `hakrawler`.

### Phase 3: Dynamic Discovery (Playwright, optional)
Launches a headless Chromium browser to intercept all network requests, capturing dynamically-loaded JavaScript bundles and lazy-loaded modules.

### Phase 4: Download & Deduplicate
- Downloads all discovered JS files
- Computes SHA256 for each file
- Skips duplicate files (same content, different URLs)
- Saves unique files with collision-safe filenames
- Records full metadata

### Phase 5: Analysis
Each JS file is analyzed using:
- **Regex patterns** for fast extraction of endpoints, secrets, URLs
- **AST parsing** (via esprima) for structural analysis of non-minified JS

### Phase 6: Reporting
Generates all output files including the comprehensive final report.

---

## Detection Capabilities

### API Endpoints
- `/api/v1/`, `/api/v2/` paths
- GraphQL endpoints (`/graphql`)
- REST paths (`/rest/`, `/v1/`, `/v2/`, `/v3/`)
- `fetch()`, `axios.get()`, `xhr.open()` call targets
- `.json` and `.xml` resource files

### Secrets & Credentials
- API keys (`api_key`, `apikey`, etc.)
- Auth tokens (`access_token`, `refresh_token`, `bearer`)
- JWT tokens (including raw `eyJ...` tokens)
- Passwords and secrets
- AWS credentials (`aws_access_key_id`, `aws_secret_access_key`)
- Firebase, Supabase, Stripe, Twilio credentials
- PEM private keys

### Interesting Keywords
`admin`, `internal`, `debug`, `dev`, `staging`, `test`, `beta`, `featureflag`, `experiment`, `mock`, `sandbox`, `todo`, `fixme`, `localhost`

---

## Safe Re-runs

JS Scout is designed for safe re-runs against the same target:
- Already-downloaded files are skipped (checked via SHA256)
- Metadata is loaded from previous runs
- New files are appended, not overwritten

---

## Legal Notice

This tool is intended for authorized security testing only. Always obtain explicit written permission before scanning any target. Unauthorized use may violate computer fraud and abuse laws.

---

## Architecture

```
js_scout/
├── js_scout.py              # CLI entry point
├── crawler/
│   ├── gau_crawler.py       # Passive URL discovery via gau
│   ├── katana_crawler.py    # Active crawling via katana/hakrawler
│   ├── playwright_crawler.py # Dynamic JS discovery via headless browser
│   └── direct_scraper.py    # HTTP fallback scraper
├── downloader/
│   └── js_downloader.py     # Async JS downloader with deduplication
├── analyzer/
│   └── js_analyzer.py       # Regex + AST analysis engine
├── reporter/
│   └── report_generator.py  # Report generation
├── utils/
│   ├── target.py            # URL normalization, directory management
│   └── logger.py            # Logging setup
└── requirements.txt
```
