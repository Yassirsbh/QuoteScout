"""Cookie Extractor — estrae cookie di sessione e CSRF token via Playwright async.

Replica il pattern reale dei siti che usano Akamai/DataDome:
il browser visita la pagina principale, il server imposta i cookie anti-bot
e inietta il CSRF token nel meta tag. Questi vengono poi usati
nelle chiamate API successive tramite requests (più efficienti).
"""

import random
import sys
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.utils.logging_config import get_logger

BASE_URL = "http://localhost:8765"
logger = get_logger("cookie_extractor")


async def simulate_human_interaction(page) -> None:
    """Simula comportamento umano per bypassare rilevamento bot."""
    # Scroll verso il basso — metodo nativo, no JS
    await page.mouse.wheel(0, random.randint(300, 500))
    await page.wait_for_timeout(random.randint(1500, 2500))

    # Accetta cookie banner se presente
    try:
        visible = await page.is_visible("#cookie-banner", timeout=2000)
        if visible:
            await page.click("#cookie-accept", timeout=2000)
            await page.wait_for_timeout(random.randint(500, 1000))
    except Exception:
        pass

    # Scroll verso l'alto — metodo nativo, no JS
    await page.mouse.wheel(0, -random.randint(200, 400))
    await page.wait_for_timeout(random.randint(800, 1500))

    # Movimento mouse — metodo nativo, no JS
    await page.mouse.move(random.randint(100, 800), random.randint(100, 600))
    await page.wait_for_timeout(random.randint(300, 700))


async def extract_fresh_cookies(target_url: str = BASE_URL) -> dict | None:
    """Estrae cookie di sessione e CSRF token via Playwright.

    Naviga alla pagina principale, simula comportamento umano,
    legge il CSRF dal meta tag e restituisce tutto in un dict.

    Returns:
        {"cookies": {name: value}, "csrf_token": "..."} oppure None se fallisce.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )

        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="it-IT",
            timezone_id="Europe/Rome",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/123.0.0.0 Safari/537.36"
            ),
            extra_http_headers={
                "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
                "sec-ch-ua": '"Chromium";v="123", "Not:A-Brand";v="8"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
            },
        )

        page = await context.new_page()

        try:
            logger.info(f"Navigating to {target_url}...")
            await page.goto(target_url, wait_until="networkidle")
            await page.wait_for_timeout(random.randint(2000, 3500))

            await simulate_human_interaction(page)

            # Leggi CSRF dal meta tag — no JS, metodo nativo Playwright
            csrf_token = await page.get_attribute('meta[name="csrf-token"]', "content")
            if not csrf_token:
                logger.info("CSRF token not found in meta tag")

            cookies = await context.cookies()
            cookies_dict = {c["name"]: c["value"] for c in cookies}

            logger.info(f"Extracted {len(cookies_dict)} cookies, csrf_token={'present' if csrf_token else 'missing'}")

            return {
                "cookies": cookies_dict,
                "csrf_token": csrf_token,
            }

        except Exception as e:
            logger.error(f"Cookie extraction failed: {e}")
            return None

        finally:
            await browser.close()
