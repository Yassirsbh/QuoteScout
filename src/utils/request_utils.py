"""Utility per sessioni HTTP — User-Agents, session factory, date generation.

- Pool di User-Agent realistici con header browser-specific
- Session factory con proxy BrightData-style (configurabile via PROXY_URL)
- Generatori di date e compleanni per profili assicurativi
"""

import datetime
import random
import uuid

import requests

from src.utils.proxy_config import get_proxy_config


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
]


def get_random_user_agent() -> str:
    return random.choice(USER_AGENTS)


def get_matching_headers(user_agent: str) -> dict:
    """Restituisce header coerenti con il browser del User-Agent specificato."""
    headers = {
        "User-Agent": user_agent,
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }

    if "Chrome" in user_agent and "Edg" not in user_agent and "Firefox" not in user_agent:
        chrome_version = "124" if "124.0" in user_agent else "123"
        headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
            "sec-ch-ua": f'"Chromium";v="{chrome_version}", "Google Chrome";v="{chrome_version}", "Not-A.Brand";v="99"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"' if "Windows" in user_agent else '"macOS"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        })
    elif "Firefox" in user_agent:
        headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "de,en-US;q=0.7,en;q=0.3",
            "TE": "trailers",
        })
    elif "Safari" in user_agent and "Chrome" not in user_agent:
        headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9",
        })
    elif "Edg" in user_agent:
        headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        })

    return headers


def create_random_session(country_code: str = "de") -> requests.Session:
    """Crea una requests.Session con UA random e proxy per-country (se configurato).

    In produzione usa BrightData sticky session con country routing:
    http://brd-customer-...-country-{country}:{session_id}@brd.superproxy.io:33335

    Args:
        country_code: Codice paese ISO 2-lettere (de, fr, it, ch, ...)

    Returns:
        Session configurata con UA random e proxy se PROXY_URL è impostata.
    """
    session = requests.Session()
    user_agent = get_random_user_agent()
    session.headers.update(get_matching_headers(user_agent))

    proxy = get_proxy_config()
    if proxy:
        # country_code usato dal proxy provider per routing geografico
        # (es. BrightData sticky session con country-{code} nel URL)
        session.headers["X-Proxy-Country"] = country_code
        session.proxies.update(proxy)

    return session


def generate_dates() -> tuple[datetime.date, datetime.date]:
    """Genera le date di inizio e fine polizza assicurativa.

    Inizio = oggi + 30 giorni, aggiustato se cade nel weekend.
    Fine = inizio + 1 anno.

    Returns:
        (start_date, end_date)
    """
    today = datetime.date.today()
    start = today + datetime.timedelta(days=30)

    # Salta il weekend: sabato → lunedì (+2), domenica → lunedì (+1)
    if start.weekday() == 5:  # sabato
        start += datetime.timedelta(days=2)
    elif start.weekday() == 6:  # domenica
        start += datetime.timedelta(days=1)

    end = start.replace(year=start.year + 1)
    if end.weekday() == 5:
        end += datetime.timedelta(days=2)
    elif end.weekday() == 6:
        end += datetime.timedelta(days=1)

    return start, end


def generate_birthday(age: int, license_date: str | None = None) -> datetime.date:
    """Genera una data di nascita casuale per l'età specificata.

    Se license_date è fornita, la data di nascita sarà al massimo
    (license_date - 18 anni) per garantire che il conducente avesse
    almeno 18 anni al momento del conseguimento della patente.

    Args:
        age: Età in anni
        license_date: Data conseguimento patente in formato "YYYY-MM-DD" (opzionale)

    Returns:
        Data di nascita casuale
    """
    today = datetime.date.today()
    year = today.year - age

    start_date = datetime.date(year, 1, 1)

    if license_date:
        license_dt = datetime.datetime.strptime(license_date, "%Y-%m-%d").date()
        max_birth = license_dt.replace(year=license_dt.year - 18)
        end_date = min(max_birth, datetime.date(year, today.month, today.day))
    else:
        end_date = datetime.date(year, today.month, today.day)

    if end_date <= start_date:
        if license_date:
            # Il vincolo patente prevale: genera una data nel range [max_birth-2y, max_birth]
            adjusted_start = max_birth.replace(year=max_birth.year - 2, month=1, day=1)
            delta = (max_birth - adjusted_start).days
            return adjusted_start + datetime.timedelta(days=random.randint(0, delta))
        return start_date

    delta = (end_date - start_date).days
    return start_date + datetime.timedelta(days=random.randint(0, delta))
