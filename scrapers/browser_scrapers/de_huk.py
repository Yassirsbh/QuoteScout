"""Scraper DE HUK — browser automation Playwright con helper functions per step.

- Una funzione helper dedicata per ogni step del form (leggibilità e testabilità)
- get_launch_args() + new_context() per anti-fingerprinting
- Navigazione in due fasi: root per cookie di sessione, poi form
- extract_premium() come entry point pubblico

Coverage mapping:
    0 → BASE_COVERAGE
    5 → FULL_CLASSIC
    6 → FULL_PREMIUM
"""

import re
import sys
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.utils.browser_utils import enable_network_filter, get_launch_args, new_context
from src.utils.cleaning import clean_premium
from src.utils.exceptions import MissingPremiumException, ScraperException
from src.utils.logger import Logger

BASE_URL = "http://localhost:8765"
FORM_URL = f"{BASE_URL}/form/auto-quote"


def _generate_start_date() -> str:
    """Data di inizio polizza: oggi + 14 giorni."""
    start = date.today() + timedelta(days=14)
    return start.strftime("%d.%m.%Y")


def accept_cookies(page: Page) -> None:
    """Accetta il cookie banner se presente."""
    try:
        page.get_by_role("button", name="Accept").click(timeout=3000)
        page.wait_for_timeout(500)
    except Exception:
        pass


def fill_brand_code(page: Page, brand_code: str) -> None:
    """Step 1a: codice marca veicolo (HSN/codice interno)."""
    page.get_by_role("textbox", name="Brand Code").fill(brand_code)
    page.wait_for_timeout(300)


def fill_model_code(page: Page, model_code: str) -> None:
    """Step 1b: codice modello veicolo (TSN/codice interno)."""
    page.get_by_role("textbox", name="Model Code").fill(model_code)
    page.wait_for_timeout(300)


def fill_insurance_dates(page: Page, start_date: str, reg_date: str) -> None:
    """Step 1c: date inizio polizza e prima immatricolazione."""
    page.get_by_role("textbox", name="Insurance Start").fill(start_date)
    page.wait_for_timeout(300)
    page.get_by_role("textbox", name="First Registration").fill(reg_date)
    page.wait_for_timeout(300)


def fill_location_and_financing(page: Page, zipcode: str) -> None:
    """Step 1d: CAP residenza + tipo finanziamento → avanza al prossimo step."""
    page.get_by_role("spinbutton", name="Zipcode").fill(zipcode)
    page.wait_for_timeout(300)
    page.get_by_role("radio", name="Self-financed").click()
    page.wait_for_timeout(300)
    page.get_by_test_id("forward-button").get_by_role("button", name="Continue").click()
    page.wait_for_timeout(800)


def fill_birthdate(page: Page, birthdate: str) -> None:
    """Step 2: data di nascita conducente → avanza."""
    page.get_by_role("textbox", name="Birthdate").fill(birthdate)
    page.wait_for_timeout(300)
    page.get_by_test_id("forward-button").get_by_role("button", name="Continue").click()
    page.wait_for_timeout(800)


def fill_mileage_and_drivers(page: Page, annual_mileage: str) -> None:
    """Step 3: percorrenza annua (migliaia di km) + nessun guidatore aggiuntivo → avanza."""
    page.get_by_role("textbox", name="Annual Kilometers").fill(annual_mileage)
    page.wait_for_timeout(300)
    page.get_by_role("radio", name="No additional drivers").click()
    page.wait_for_timeout(300)
    page.get_by_test_id("forward-button").get_by_role("button", name="Continue").click()
    page.wait_for_timeout(800)


def fill_insurance_history(page: Page, bonus_malus: str) -> None:
    """Step 4: classe bonus-malus + no sinistri → avanza ai risultati."""
    page.get_by_role("combobox", name="Bonus-Malus Class").select_option(label=bonus_malus)
    page.wait_for_timeout(300)
    page.get_by_role("radio", name="No claims in last 3 years").click()
    page.wait_for_timeout(300)
    page.get_by_test_id("forward-button").get_by_role("button", name="Continue").click()
    page.wait_for_timeout(1500)


def _parse_price(text: str) -> float | None:
    """Estrae il prezzo float da una stringa tipo '€450.00 / year'."""
    match = re.search(r"€\s*([\d.,]+)|([\d.,]+)\s*€", text)
    if not match:
        return None
    raw = match.group(1) or match.group(2)
    try:
        return clean_premium(raw)
    except Exception:
        return None


def extract_base_price(page: Page) -> dict | None:
    """Seleziona BASE coverage e legge il premio annuale."""
    page.get_by_test_id("select-base").get_by_role("button", name="Select").click()
    page.wait_for_timeout(800)

    element = page.get_by_test_id("price-base")
    if element.count() == 0:
        return None
    price = _parse_price(element.text_content() or "")
    return {0: price} if price else None


def extract_full_prices(page: Page) -> dict | None:
    """Seleziona FULL coverage e legge i premi classic e premium."""
    page.get_by_test_id("select-full").get_by_role("button", name="Select").click()
    page.wait_for_timeout(800)

    prices: dict[int, float] = {}
    for test_id, coverage_key in [("price-classic", 5), ("price-premium", 6)]:
        el = page.get_by_test_id(test_id)
        if el.count() > 0:
            price = _parse_price(el.text_content() or "")
            if price:
                prices[coverage_key] = price
    return prices if prices else None


def extract_premium(params: dict, proxies: dict | None = None) -> tuple[dict, dict]:
    """Entry point: esegue il form HUK DE e restituisce i premi.

    Navigazione in due fasi (come tutti i siti anti-bot reali):
    1. Carica la root per ottenere il cookie di sessione
    2. Naviga al form

    Args:
        params: Profilo con car_brand_code, car_model_code, zipcode,
                bonus_malus, annual_mileage, birthdate, license_date, coverage
        proxies: Config proxy BrightData-style (opzionale)

    Returns:
        ({"de_huk": {coverage_int: premium_float}}, params_dict)

    Raises:
        ScraperException: Se il form non risponde o i prezzi non vengono trovati.
    """
    correlation_id = params.get("correlation_id", "n/a")
    logger = Logger(correlation_id=correlation_id, country="de", caller_id="de_huk")

    with sync_playwright() as p:
        logger.info("Launching browser...")
        browser = p.chromium.launch(
            headless=True,
            proxy=proxies,
            args=get_launch_args(),
        )
        context = new_context(browser)
        page = context.new_page()
        enable_network_filter(page)

        try:
            # Fase 1: root per stabilire cookie di sessione (anti-bot pattern)
            page.goto(BASE_URL, wait_until="networkidle")
            page.wait_for_timeout(500)

            logger.info("Navigating to quote form...")
            page.goto(FORM_URL, wait_until="networkidle")

            accept_cookies(page)

            # Step 1 — Veicolo
            fill_brand_code(page, params["car_brand_code"])
            fill_model_code(page, params["car_model_code"])
            fill_insurance_dates(page, _generate_start_date(), params["license_date"])
            fill_location_and_financing(page, params["zipcode"])

            # Step 2 — Anagrafica
            fill_birthdate(page, params["birthdate"])

            # Step 3 — Percorrenza
            mileage_thousands = str(int(int(params["annual_mileage"]) / 1000))
            fill_mileage_and_drivers(page, mileage_thousands)

            # Step 4 — Storia assicurativa
            bonus_malus_label = f"SF {params['bonus_malus']}"
            fill_insurance_history(page, bonus_malus_label)

            # Estrazione prezzi in base alla copertura richiesta
            coverage = params.get("coverage", "base")
            if coverage == "base":
                prices = extract_base_price(page)
            else:
                prices = extract_full_prices(page)

            if not prices:
                raise MissingPremiumException()

            logger.info(f"Extracted prices: {prices}")
            return {"de_huk": prices}, params

        except MissingPremiumException:
            screenshot_path = Path("screenshots") / f"error_de_huk_{params.get('car_brand_code', 'unknown')}.png"
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshot_path))
            logger.error(f"Missing premium — screenshot saved: {screenshot_path}")
            raise ScraperException(
                "Missing premium.",
                exception_type="MISSING PREMIUM",
                payload=str(params),
            )
        except Exception as e:
            logger.error(f"Browser automation error: {e}")
            raise ScraperException(
                str(e),
                exception_type="BROWSER ERROR",
                payload=str(params),
            )
        finally:
            browser.close()
            logger.info("Browser closed")
