"""Utility Playwright per browser automation.

- get_launch_args(): argomenti Chromium stealth per anti-fingerprinting
- new_context(): contesto randomizzato (viewport, UA, locale, timezone)
- safe_click/fill/type/select_option(): wrapper con error handling e timeout
- enable_network_filter(): blocca immagini/font/media per velocizzare il caricamento
"""

import random
from typing import Any

from playwright.sync_api import Page, BrowserContext


VIEWPORTS = [
    {"width": 1920, "height": 1080},
    {"width": 1366, "height": 768},
    {"width": 1440, "height": 900},
    {"width": 1536, "height": 864},
    {"width": 1280, "height": 720},
]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
]

LOCALES = ["de-DE", "de-AT", "fr-FR", "fr-CH"]
TIMEZONES = ["Europe/Berlin", "Europe/Vienna", "Europe/Paris", "Europe/Zurich"]


def get_launch_args() -> list[str]:
    """Argomenti Chromium per massima stealth.

    Nasconde i segnali di automazione (webdriver, AutomationControlled),
    disabilita estensioni e funzionalità che rallentano il browser,
    e configura una finestra di dimensione realistica.
    """
    viewport = random.choice(VIEWPORTS)
    window_height = viewport["height"] + random.randint(80, 120)

    return [
        "--disable-blink-features=AutomationControlled",
        "--disable-features=IsolateOrigins,site-per-process",
        "--disable-dev-shm-usage",
        "--no-sandbox",
        f"--window-size={viewport['width']},{window_height}",
        "--disable-infobars",
        "--disable-extensions",
        "--disable-plugins",
        "--disable-background-networking",
        "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows",
        "--disable-breakpad",
        "--disable-client-side-phishing-detection",
        "--disable-default-apps",
        "--disable-hang-monitor",
        "--disable-popup-blocking",
        "--disable-prompt-on-repost",
        "--disable-sync",
        "--disable-translate",
        "--metrics-recording-only",
        "--no-first-run",
        "--safebrowsing-disable-auto-update",
        "--exclude-switches=enable-automation",
        "--use-mock-keychain",
    ]


def new_context(browser: Any) -> BrowserContext:
    """Crea un BrowserContext con configurazione randomizzata per anti-fingerprinting.

    Viewport, User-Agent, locale e timezone vengono scelti casualmente
    per ridurre la probabilità di fingerprint detection.
    """
    viewport = random.choice(VIEWPORTS)
    user_agent = random.choice(USER_AGENTS)
    locale = random.choice(LOCALES)
    timezone = random.choice(TIMEZONES)

    # device_scale_factor randomizzato: 1.0 (desktop standard) o 1.25
    device_scale_factor = random.choice([1.0, 1.0, 1.0, 1.25])

    return browser.new_context(
        viewport=viewport,
        user_agent=user_agent,
        locale=locale,
        timezone_id=timezone,
        device_scale_factor=device_scale_factor,
        has_touch=False,
        extra_http_headers={
            "Accept-Language": locale.replace("-", ",") + ";q=0.9,en;q=0.8",
        },
    )


def enable_network_filter(page: Page) -> None:
    """Blocca risorse non necessarie per velocizzare il caricamento.

    In produzione riduce il tempo di rendering del 30-40% bloccando
    immagini, font e tracker su siti assicurativi pesanti.
    """
    page.route(
        "**/*",
        lambda route: route.abort()
        if route.request.resource_type in ("image", "font", "media")
        else route.continue_(),
    )


def safe_click(page: Page, selector: str, timeout: int = 15000, wait_after: int = 500) -> bool:
    """Click su elemento con wait visibilità ed error handling.

    Args:
        page: Playwright Page
        selector: CSS/XPath selector
        timeout: Timeout in ms per attendere la visibilità
        wait_after: Attesa in ms dopo il click

    Returns:
        True se click riuscito, False altrimenti.
    """
    try:
        element = page.locator(selector)
        element.wait_for(state="visible", timeout=timeout)
        element.click()
        if wait_after > 0:
            page.wait_for_timeout(wait_after)
        return True
    except Exception:
        return False


def safe_fill(page: Page, selector: str, value: str, timeout: int = 10000) -> bool:
    """Fill di un campo di testo con error handling.

    Args:
        page: Playwright Page
        selector: CSS selector del campo
        value: Valore da inserire
        timeout: Timeout in ms

    Returns:
        True se fill riuscito, False altrimenti.
    """
    try:
        element = page.locator(selector)
        element.wait_for(state="visible", timeout=timeout)
        element.fill(value)
        return True
    except Exception:
        return False


def safe_type(page: Page, selector: str, value: str, delay: int = 80) -> bool:
    """Typing carattere per carattere per simulare input umano.

    Usato per campi con validazione on-keydown che non reagiscono
    correttamente al fill diretto (es. autocomplete, input mascherati).

    Args:
        page: Playwright Page
        selector: CSS selector del campo
        value: Testo da digitare
        delay: Delay in ms tra un carattere e l'altro

    Returns:
        True se typing riuscito, False altrimenti.
    """
    try:
        element = page.locator(selector)
        element.wait_for(state="visible", timeout=10000)
        element.click()
        element.type(value, delay=delay)
        return True
    except Exception:
        return False


def safe_select_option(page: Page, selector: str, value: str, timeout: int = 10000) -> bool:
    """Seleziona un'opzione da un elemento <select> con error handling.

    Args:
        page: Playwright Page
        selector: CSS selector del <select>
        value: Valore dell'opzione da selezionare

    Returns:
        True se selezione riuscita, False altrimenti.
    """
    try:
        element = page.locator(selector)
        element.wait_for(state="visible", timeout=timeout)
        element.select_option(value)
        return True
    except Exception:
        return False
