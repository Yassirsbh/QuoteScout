"""Hybrid Scraper — bypass anti-bot con Playwright + bulk processing con requests.

- Playwright (async) estrae cookie di sessione e CSRF token bypassando l'anti-bot
- requests (sync) usa quei token per chiamate API efficienti
- In caso di 403/428, refresh automatico dei cookie e retry

Tipico su portali con protezione Akamai/DataDome: il primo caricamento
richiede browser per ottenere i cookie, poi le chiamate REST usano quei token.
"""

import asyncio
import json
import random
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.utils.exceptions import ScraperException
from src.utils.logging_config import get_logger
from scrapers.hybrid_scraper.cookie_extractor import extract_fresh_cookies

BASE_URL = "http://localhost:8765/api/v1"
logger = get_logger("hybrid_scraper", log_file="hybrid_scraper.log")


def build_headers(csrf_token: str) -> dict:
    """Costruisce gli header HTTP con User-Agent e CSRF token."""
    return {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "X-XSRF-TOKEN": csrf_token,
    }


def get_quote_id(cookies: dict, headers: dict) -> tuple[str | None, bool]:
    """Ottiene un quote ID dalla pagina del form.

    Returns:
        (quote_id, need_refresh) — need_refresh=True se anti-bot ha bloccato.
    """
    logger.info("Getting quote ID from form page...")
    try:
        response = requests.get(
            "http://localhost:8765/form/auto-quote",
            cookies=cookies,
            headers=headers,
            timeout=10,
        )

        if response.status_code in (403, 428):
            logger.warning(f"Anti-bot triggered ({response.status_code}). Need fresh cookies.")
            return None, True

        response.raise_for_status()

        # Estrai partialQuoteId dal tag script nella pagina HTML
        import re
        match = re.search(r'"partialQuoteId":"([^"]+)"', response.text)
        quote_id = match.group(1) if match else f"pq_{random.randint(100000, 999999)}"
        logger.info(f"Quote ID: {quote_id}")
        return quote_id, False

    except requests.RequestException as e:
        logger.error(f"Request failed: {e}")
        return None, False


def submit_quote(
    cookies: dict,
    headers: dict,
    payload: dict,
    max_retries: int = 3,
    retry_delay: float = 2.0,
) -> tuple[str | None, bool]:
    """Invia la richiesta di preventivo con retry su errori transitori.

    Returns:
        (quote_token, need_refresh) — need_refresh=True se anti-bot ha bloccato.
    """
    for attempt in range(max_retries):
        try:
            response = requests.post(
                f"{BASE_URL}/quotes/submit",
                cookies=cookies,
                headers=headers,
                json=payload,
                timeout=15,
            )

            if response.status_code == 200:
                token = response.json().get("quote_id")
                logger.info(f"Quote submitted. Token: {token}")
                return token, False

            if response.status_code in (403, 428):
                logger.warning(f"Anti-bot triggered on attempt {attempt + 1}")
                return None, True

            if attempt < max_retries - 1:
                wait = retry_delay * (2 ** attempt) + random.uniform(0, 1)
                logger.warning(f"Status {response.status_code}, retry in {wait:.1f}s...")
                time.sleep(wait)

        except requests.RequestException as e:
            logger.error(f"Request error on attempt {attempt + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)

    logger.error(f"Quote submission failed after {max_retries} attempts")
    return None, False


def poll_results(
    cookies: dict,
    headers: dict,
    token: str,
    wait_seconds: float = 2.5,
    max_polls: int = 5,
) -> dict | None:
    """Polling dei risultati del preventivo fino al completamento del calcolo."""
    logger.info(f"Waiting {wait_seconds}s for quote calculation...")
    time.sleep(wait_seconds)

    for attempt in range(max_polls):
        try:
            response = requests.get(
                f"{BASE_URL}/quotes/results/{token}",
                cookies=cookies,
                headers=headers,
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()

            if data.get("status") == "completed":
                logger.info(f"Results ready after {attempt + 1} poll(s)")
                return data

            logger.info(f"Still calculating... (poll {attempt + 1}/{max_polls})")
            time.sleep(wait_seconds)

        except requests.RequestException as e:
            logger.error(f"Poll error: {e}")
            time.sleep(wait_seconds)

    return None


def process_single_profile(
    profile: dict,
    cookies: dict,
    csrf_token: str,
) -> tuple[dict | None, dict | None]:
    """Processa un singolo profilo attraverso il flusso ibrido.

    Returns:
        (raw_results, payload) dove raw_results è None se anti-bot o fallimento.
    """
    logger.info(f"Processing: {profile['name']} {profile['surname']}")
    headers = build_headers(csrf_token)

    quote_id, need_refresh = get_quote_id(cookies, headers)
    if need_refresh:
        return None, None
    if not quote_id:
        logger.error("Failed to get quote ID")
        return None, None

    payload = {
        "vehicle_year": profile["vehicle_year"],
        "vehicle_brand": profile["vehicle_brand"],
        "vehicle_model": profile["vehicle_model"],
        "zipcode": profile["address"]["zipcode"],
        "birth_date": profile["birth_date"],
        "email": profile["email"],
        "phone": profile["phone"],
        "city": profile["address"]["city"],
        "partial_quote_id": quote_id,
    }

    token, need_refresh = submit_quote(cookies, headers, payload)
    if need_refresh:
        return None, None
    if not token:
        logger.error("Failed to submit quote")
        return None, None

    return poll_results(cookies, headers, token), payload


def refresh_auth() -> tuple[dict, str] | tuple[None, None]:
    """Estrae nuovi cookie e CSRF token via Playwright.

    Returns:
        (cookies_dict, csrf_token) oppure (None, None) se fallisce.
    """
    logger.info("Refreshing cookies via Playwright...")
    auth = asyncio.run(extract_fresh_cookies())
    if not auth:
        logger.error("Cookie refresh failed")
        return None, None
    return auth.get("cookies", {}), auth.get("csrf_token")


def get_premium(profile: dict, correlation_id: str) -> tuple[dict, dict] | None:
    """Entry point per il dispatcher.

    Esegue il flusso ibrido completo (cookie Playwright + requests) e
    restituisce il primo premio disponibile nel formato standard.

    Args:
        profile: Dict profilo con vehicle_year, vehicle_brand, vehicle_model,
                 address.zipcode, birth_date, email, phone, address.city
        correlation_id: UUID per tracciabilità nei log

    Returns:
        ({"hybrid_provider": {0: annual_premium}}, payload_dict) oppure None.
    """
    logger.info(f"[{correlation_id}] Starting hybrid flow for {profile.get('name')} {profile.get('surname')}")
    cookies, csrf_token = refresh_auth()
    if not cookies or not csrf_token:
        logger.error(f"[{correlation_id}] Failed to get initial session")
        return None

    result, payload = process_single_profile(profile, cookies, csrf_token)

    if result is None:
        logger.info(f"[{correlation_id}] Anti-bot triggered, refreshing and retrying...")
        cookies, csrf_token = refresh_auth()
        if cookies and csrf_token:
            result, payload = process_single_profile(profile, cookies, csrf_token)

    if result and result.get("status") == "completed":
        offers = result.get("offers", [])
        if not offers:
            logger.error(f"[{correlation_id}] No offers in completed result")
            return None
        annual_premium = float(offers[0]["annual_premium"])
        logger.info(f"[{correlation_id}] Extracted premium: {annual_premium}")
        return {"hybrid_provider": {0: annual_premium}}, payload

    logger.error(f"[{correlation_id}] Hybrid flow failed")
    return None


def process_multiple_profiles(profiles: list[dict]) -> list[dict]:
    """Processa più profili con refresh automatico dei cookie anti-bot."""
    cookies, csrf_token = refresh_auth()
    if not cookies or not csrf_token:
        logger.error("Failed to get initial session. Aborting.")
        return []

    results = []
    for i, profile in enumerate(profiles, 1):
        logger.info(f"\n{'=' * 50}")
        logger.info(f"Profile {i}/{len(profiles)}: {profile['name']} {profile['surname']}")
        logger.info(f"{'=' * 50}")

        result, payload = process_single_profile(profile, cookies, csrf_token)

        if result is None:
            # Cookie scaduti o anti-bot — refresh e riprova una volta
            logger.info("Anti-bot triggered. Refreshing cookies and retrying...")
            cookies, csrf_token = refresh_auth()
            if cookies and csrf_token:
                result, payload = process_single_profile(profile, cookies, csrf_token)
            else:
                logger.error("Cookie refresh failed — skipping profile")

        if result and result.get("status") == "completed":
            offers = result.get("offers", [])
            logger.info(f"SUCCESS: {len(offers)} offers extracted")
            for offer in offers:
                rec = " [RECOMMENDED]" if offer.get("recommended") else ""
                logger.info(f"  - {offer['name']}{rec}: €{offer['annual_premium']}/year")
            results.append({
                "profile": f"{profile['name']} {profile['surname']}",
                "success": True,
                "offers": offers,
            })
        else:
            logger.error(f"FAILED: {profile['name']} {profile['surname']}")
            results.append({
                "profile": f"{profile['name']} {profile['surname']}",
                "success": False,
                "offers": [],
            })

        if i < len(profiles):
            delay = random.uniform(1.5, 3.0)
            logger.info(f"Rate limiting: waiting {delay:.1f}s...")
            time.sleep(delay)

    return results


def main():
    profiles_path = Path(__file__).parent / "profiles.json"
    with open(profiles_path, "r", encoding="utf-8") as f:
        profiles = json.load(f)

    logger.info("=" * 60)
    logger.info("HYBRID SCRAPER STARTED")
    logger.info(f"Processing {len(profiles)} profiles")
    logger.info("=" * 60)

    results = process_multiple_profiles(profiles)

    logger.info("\n" + "=" * 60)
    logger.info("SUMMARY")
    logger.info("=" * 60)
    successful = sum(1 for r in results if r["success"])
    logger.info(f"Successful: {successful}/{len(results)}")
    for r in results:
        status = "SUCCESS" if r["success"] else "FAILED"
        logger.info(f"  {r['profile']}: {status}")


if __name__ == "__main__":
    main()
