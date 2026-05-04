# QuoteScout

**Insurance quote scraping portfolio — professional-grade patterns against a realistic mock server.**

Six site-specific scrapers (DE + FR), a FastAPI mock server with anti-bot middleware, structured JSON logging with correlation IDs, and a full pytest suite. Every pattern mirrors production scraping architecture.

---

## Scrapers

| Scraper | Technique | Pattern |
|---|---|---|
| `de_allianz.py` | `requests` | Hardcoded JWT · dual POST (MTPL + MOD) |
| `de_sparkasse.py` | `requests` | Single POST · named product parsing |
| `de_huk.py` | `playwright` | Multi-step form · anti-fingerprinting · helper functions per step |
| `fr_allianz.py` | `requests` | 10-step cascading session (CSRF → vehicle lookup → submit → poll) |
| `fr_groupama.py` | `requests` | City lookup GET · POST tarif · monthly→annual conversion |
| `hybrid_scraper` | `playwright` + `requests` | Async cookie extraction · requests bulk API calls · auto cookie refresh |

All scrapers return the same tuple format:

```python
({"site_name": {coverage_int: premium_float}}, payload)
# e.g. ({"de_allianz": {0: 504.66, 5: 573.73, 8: 876.15}}, '{"hsn": "0603", ...}')
```

---

## Mock Server

A FastAPI server that replicates real insurance portal behaviour — no external dependencies, fully deterministic.

| Feature | Implementation |
|---|---|
| Session + CSRF | `POST /api/v1/session/start` sets `_session_token` cookie + CSRF token |
| Cascading vehicle lookup | year → brand → model → body type → fuel type → characteristics |
| Async quote polling | `POST /api/v1/quotes/submit` → poll `GET /api/v1/quotes/results/{id}` |
| JWT auth | `POST /providers/de-allianz/offers` requires `X-Kraft-Business-JWT` header |
| Anti-bot middleware | Rate limiting · 5% random 428 challenge · session cookie enforcement |
| Browser form | `GET /form/auto-quote` — real HTML multi-step form for Playwright |

---

## Architecture

```
scrapers/
├── main.py                      # Dispatcher: scrape_de_profile() / scrape_fr_profile()
│                                # Tenacity retry on ScraperException
├── request_scrapers/
│   ├── de_allianz.py            # JWT + dual POST
│   ├── de_sparkasse.py          # Single POST
│   ├── fr_allianz.py            # 10-step cascading session
│   ├── fr_groupama.py           # City lookup + tarif POST
│   ├── profiles_de.json         # 3 DE profiles
│   └── profiles_fr.json         # 3 FR profiles
├── browser_scrapers/
│   ├── de_huk.py                # Playwright form automation
│   └── profiles_de.json
└── hybrid_scraper/
    ├── main.py                  # Hybrid entry point + get_premium()
    └── cookie_extractor.py      # Async Playwright cookie extraction

src/utils/
├── cleaning.py                  # clean_premium(): "1.234,56" → 1234.56
├── request_utils.py             # USER_AGENTS · create_random_session() · generate_dates()
├── logger.py                    # JSON structured logger (correlationId, country, severity)
├── browser_utils.py             # get_launch_args() · new_context() · safe_click/fill/type
├── exceptions.py                # ScraperException(msg, type, payload, headers, response)
├── session_manager.py           # safe_request() · retry_on_scraper_error()
└── proxy_config.py              # BrightData-style proxy config via PROXY_URL env var

mock_server/
├── main.py
├── routers/                     # session · vehicles · locations · quotes · form · providers
├── middleware/anti_bot.py       # Rate limit + CSRF + random challenge
└── data/vehicles_db.json

tests/
├── conftest.py                  # Starts mock server once per session on :8765
├── test_mock_server.py          # All provider + session endpoints
├── test_request_scrapers.py     # de_allianz · de_sparkasse · fr_groupama · fr_allianz
└── test_utils.py                # clean_premium · generate_dates · generate_birthday · data_parser
```

---

## Quick Start

**Requirements:** Python 3.11+, [uv](https://docs.astral.sh/uv/)

```bash
git clone https://github.com/your-username/quotescout.git
cd quotescout

uv venv && uv pip install -r requirements.txt
.venv/bin/playwright install chromium
```

**Run the dispatcher** (starts its own server internally via conftest, but for standalone use):

```bash
# Terminal 1 — mock server
.venv/bin/uvicorn mock_server.main:app --port 8765

# Terminal 2 — dispatcher (all 6 profiles DE + FR)
.venv/bin/python scrapers/main.py
```

**Sample output:**

```
[a3f1c8d2] de_allianz:   {0: '€504.66', 5: '€573.73', 6: '€465.60', 8: '€876.15', 9: '€993.71'}
[a3f1c8d2] de_sparkasse: {0: '€420.73', 5: '€698.80'}
[a3f1c8d2] de_huk:       {0: '€450.00'}

[9b2e7f14] fr_allianz:   {0: '€1216.00'}
[9b2e7f14] fr_groupama:  {0: '€642.72', 8: '€640.68'}
```

**Run tests:**

```bash
.venv/bin/pytest tests/ -v
# 50 passed
```

---

## Key Utilities

**`clean_premium()`** — handles mixed European/Anglo-American number formats:
```python
clean_premium("1.234,56")  # → 1234.56
clean_premium("1,234.56")  # → 1234.56
clean_premium("€ 450,00")  # → 450.0
```

**`Logger`** — JSON structured logging with correlation ID:
```python
logger = Logger(correlation_id="a3f1c8d2", country="de", caller_id="de_allianz")
logger.info("Session started")
# {"correlationId": "a3f1c8d2", "country": "de", "callerId": "de_allianz",
#  "severity": "INFO", "message": "Session started"}
```

**`create_random_session(country_code)`** — randomised UA + browser-matching headers + optional BrightData proxy:
```python
session = create_random_session("de")  # picks random Chrome/Firefox/Safari UA
```

**`ScraperException`** — carries full context for production debugging:
```python
raise ScraperException(
    "Missing premium",
    exception_type="MISSING PREMIUM",
    payload=json.dumps(payload),
    headers=dict(session.headers),
    response=response.text,
)
```

---

## Tech Stack

- **Python** 3.11+
- **HTTP:** `requests`
- **Browser automation:** `playwright` (sync + async)
- **Mock server:** `fastapi` + `uvicorn`
- **Retry:** `tenacity`
- **Parsing:** `beautifulsoup4`
- **Testing:** `pytest` + `httpx`

---

## License

MIT — Portfolio project for demonstration purposes. All profiles use fictional data.
