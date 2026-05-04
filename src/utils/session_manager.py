"""Session manager con retry logic, backoff e Tenacity decorator.

Wrappa requests.Session con retry automatico (urllib3) e fornisce
il decorator retry_on_scraper_error basato su Tenacity — stesso pattern
usato in produzione con AWS Lambda.
"""

import random
import time

import requests
from requests.adapters import HTTPAdapter
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed
from urllib3.util.retry import Retry

from src.utils.exceptions import ScraperException


def create_session(
    max_retries: int = 3,
    backoff_factor: float = 1.0,
    headers: dict | None = None,
) -> requests.Session:
    """Crea una requests.Session con retry strategy su errori di rete.

    Args:
        max_retries: Tentativi totali su errori di rete
        backoff_factor: Fattore di backoff tra i retry
        headers: Header aggiuntivi da applicare alla sessione

    Returns:
        requests.Session configurata
    """
    session = requests.Session()

    retry_strategy = Retry(
        total=max_retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS", "POST"],
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    default_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
    }

    if headers:
        default_headers.update(headers)

    session.headers.update(default_headers)
    return session


def safe_request(
    session: requests.Session,
    method: str,
    url: str,
    max_retries: int = 3,
    retry_delay: float = 2.0,
    **kwargs,
) -> requests.Response:
    """Esegue una request con retry manuale ed esponential backoff con jitter.

    Utile quando il retry integrato non basta (es. anti-bot 403).

    Args:
        session: requests.Session
        method: Metodo HTTP
        url: URL target
        max_retries: Numero di retry
        retry_delay: Delay base tra i retry (raddoppia ad ogni tentativo)
        **kwargs: Argomenti aggiuntivi per requests

    Returns:
        Response object

    Raises:
        requests.HTTPError: Se tutti i retry falliscono
    """
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = session.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except requests.HTTPError as e:
            last_exception = e
            if attempt < max_retries - 1:
                sleep_time = retry_delay * (2 ** attempt) + random.uniform(0, 1)
                time.sleep(sleep_time)
    raise last_exception


def retry_on_scraper_error(wait_seconds: float = 2.0, max_attempts: int = 2):
    """Decorator Tenacity per retry automatico su ScraperException.

    Equivalente a:
        @retry(wait=wait_fixed(3), stop=stop_after_attempt(2),
               retry=retry_if_exception_type(ScraperException))

    Args:
        wait_seconds: Secondi di attesa tra un tentativo e l'altro
        max_attempts: Numero massimo di tentativi

    Usage:
        @retry_on_scraper_error(wait_seconds=2, max_attempts=2)
        def get_premium(profile):
            ...
    """
    return retry(
        wait=wait_fixed(wait_seconds),
        stop=stop_after_attempt(max_attempts),
        retry=retry_if_exception_type(ScraperException),
        reraise=True,
    )
