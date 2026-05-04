"""Scraper FR Allianz — multi-step session con cascading vehicle lookup.

- Inizializzazione sessione con CSRF token (step 1)
- Cascading GET: anno → marca → modello → carrozzeria → carburante → caratteristiche (step 2-7)
- Lookup città da CAP (step 8)
- POST submit preventivo (step 9)
- GET polling risultati fino a calcolo completato (step 10)

Coverage mapping:
    0 → offerta principale (annualPremium dell'offer[0])
"""

import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.utils.exceptions import MissingPremiumException, ScraperException, SessionExpiredException
from src.utils.logger import Logger
from src.utils.request_utils import create_random_session, generate_birthday
from src.utils.session_manager import safe_request

BASE_URL = "http://localhost:8765/api/v1"

# In produzione: CSRF token e session cookie hardcoded (emessi dal login Allianz FR)
# Nel mock server: ottenuti dinamicamente tramite start_session()
MOCK_SESSION_HEADERS = {
    "Content-Type": "application/json",
    "Cache-Control": "no-cache",
}


def start_session(session: requests.Session, logger: Logger) -> str:
    """Inizializza la sessione e restituisce il CSRF token."""
    logger.info("Starting session...")
    response = session.post(f"{BASE_URL}/session/start", timeout=10)
    response.raise_for_status()
    data = response.json()

    csrf_token = data["csrf_token"]
    session.headers["X-XSRF-TOKEN"] = csrf_token

    logger.info(f"Session started. CSRF: {csrf_token[:8]}...")
    return csrf_token


def get_vehicle_brands(session: requests.Session, build_year: int, logger: Logger) -> list[dict]:
    """Step 2: lookup marche disponibili per anno."""
    logger.info(f"Fetching brands for year {build_year}...")
    response = safe_request(session, "GET", f"{BASE_URL}/vehicles/brands", params={"build_year": build_year})
    brands = response.json()
    logger.info(f"Found {len(brands)} brands")
    return brands


def get_vehicle_models(session: requests.Session, build_year: int, brand: str, logger: Logger) -> list[dict]:
    """Step 3: lookup modelli per marca e anno."""
    logger.info(f"Fetching models for {brand} ({build_year})...")
    response = safe_request(session, "GET", f"{BASE_URL}/vehicles/models", params={"build_year": build_year, "brand": brand})
    return response.json()


def get_body_types(session: requests.Session, build_year: int, brand: str, model: str, logger: Logger) -> list[dict]:
    """Step 4: lookup carrozzerie per modello."""
    logger.info(f"Fetching body types for {brand} {model}...")
    response = safe_request(
        session, "GET", f"{BASE_URL}/vehicles/body-types",
        params={"build_year": build_year, "brand": brand, "model": model},
    )
    return response.json()


def get_fuel_types(session: requests.Session, build_year: int, brand: str, model: str, body_type: str, logger: Logger) -> list[dict]:
    """Step 5: lookup carburanti per configurazione veicolo."""
    logger.info(f"Fetching fuel types for {brand} {model} {body_type}...")
    response = safe_request(
        session, "GET", f"{BASE_URL}/vehicles/fuel-types",
        params={"build_year": build_year, "brand": brand, "model": model, "body_type": body_type},
    )
    return response.json()


def get_vehicle_characteristics(
    session: requests.Session,
    build_year: int,
    brand: str,
    model: str,
    body_type: str,
    fuel_type: str,
    logger: Logger,
) -> dict:
    """Step 6: caratteristiche tecniche complete del veicolo."""
    logger.info(f"Fetching characteristics for {brand} {model}...")
    response = safe_request(
        session, "GET", f"{BASE_URL}/vehicles/characteristics",
        params={"build_year": build_year, "brand": brand, "model": model, "body_type": body_type, "fuel_type": fuel_type},
    )
    characteristics = response.json()
    logger.info(f"Characteristics: {characteristics}")
    return characteristics


def get_city_from_zip(session: requests.Session, zipcode: str, logger: Logger) -> dict:
    """Step 7: lookup città da CAP."""
    logger.info(f"Fetching city for zipcode {zipcode}...")
    response = safe_request(session, "GET", f"{BASE_URL}/locations/zipcode/{zipcode}")
    city_info = response.json()
    logger.info(f"City: {city_info['city']}, Province: {city_info['province']}")
    return city_info


def submit_quote(
    session: requests.Session,
    profile: dict,
    city_info: dict,
    characteristics: dict,
    logger: Logger,
) -> tuple[str, dict]:
    """Step 8: invio preventivo — restituisce (quote_id, payload_inviato)."""
    logger.info("Submitting quote...")

    # Genera birth_date dinamicamente dalla età (come nel reale fr_allianz)
    age = int(round(float(profile.get("num_customer_age", "35"))))
    birth_date = generate_birthday(age).strftime("%Y-%m-%d")

    payload = {
        "vehicle_year": profile["car_year"],
        "vehicle_brand": profile["car_brand"],
        "vehicle_model": profile["car_model"],
        "vehicle_bodytype": profile["car_bodytype"],
        "vehicle_fueltype": profile["car_fueltype"],
        "zipcode": profile["zipcode"],
        "birth_date": birth_date,
        "license_year": profile.get("license_year", str(int(birth_date[:4]) + 18)),
        "first_name": profile.get("first_name", "Marco"),
        "last_name": profile.get("last_name", "Cotti"),
        "gender": profile.get("gender", "M"),
        "email": profile.get("email", "test@example.com"),
        "phone": profile.get("phone", "0634211245"),
        "city": city_info["city"],
        "province": city_info["province"],
        "vehicle_characteristics": characteristics,
    }

    response = safe_request(session, "POST", f"{BASE_URL}/quotes/submit", json=payload)
    data = response.json()
    quote_id = data["quote_id"]
    logger.info(f"Quote submitted. ID: {quote_id}")
    return quote_id, payload


def poll_results(
    session: requests.Session,
    quote_id: str,
    logger: Logger,
    max_polls: int = 5,
    poll_interval: float = 1.0,
) -> dict:
    """Step 9: polling risultati fino a calcolo completato."""
    logger.info(f"Polling results for {quote_id}...")

    for attempt in range(max_polls):
        response = safe_request(session, "GET", f"{BASE_URL}/quotes/results/{quote_id}")
        data = response.json()

        if data["status"] == "completed":
            logger.info("Quote calculation completed!")
            return data

        logger.info(f"Calculating... (attempt {attempt + 1}/{max_polls})")
        time.sleep(poll_interval)

    raise MissingPremiumException()


def get_premium(
    profile: dict,
    correlation_id: str,
) -> tuple[dict, dict]:
    """Estrae il premio Allianz FR via multi-step session.

    Args:
        profile: Dict con car_year, car_brand, car_model, car_bodytype,
                 car_fueltype, zipcode, num_customer_age, license_year
        correlation_id: UUID per tracciabilità nei log

    Returns:
        ({"fr_allianz": {0: annual_premium}}, payload_dict)

    Raises:
        ScraperException: Se lookup fallisce o premium non trovato.
        SessionExpiredException: Se la sessione scade durante lo scraping.
    """
    logger = Logger(correlation_id=correlation_id, country="fr", caller_id="fr_allianz")
    payload = None

    try:
        session = create_random_session("fr")
        session.headers.update(MOCK_SESSION_HEADERS)

        start_session(session, logger)

        build_year = int(profile["car_year"])
        brand = profile["car_brand"]
        model = profile["car_model"]
        body_type = profile["car_bodytype"]
        fuel_type = profile["car_fueltype"]

        brands = get_vehicle_brands(session, build_year, logger)
        if not any(b["code"] == brand for b in brands):
            raise ScraperException(
                f"Brand {brand} not found",
                exception_type="MISSING DATA",
            )

        models = get_vehicle_models(session, build_year, brand, logger)
        if not any(m["code"] == model for m in models):
            raise ScraperException(
                f"Model {model} not found for brand {brand}",
                exception_type="MISSING DATA",
            )

        body_types = get_body_types(session, build_year, brand, model, logger)
        if not any(bt["code"] == body_type for bt in body_types):
            raise ScraperException(
                f"Body type {body_type} not found",
                exception_type="MISSING DATA",
            )

        fuel_types = get_fuel_types(session, build_year, brand, model, body_type, logger)
        if not any(ft["code"] == fuel_type for ft in fuel_types):
            raise ScraperException(
                f"Fuel type {fuel_type} not found",
                exception_type="MISSING DATA",
            )

        characteristics = get_vehicle_characteristics(
            session, build_year, brand, model, body_type, fuel_type, logger,
        )

        city_info = get_city_from_zip(session, profile["zipcode"], logger)
        quote_id, payload = submit_quote(session, profile, city_info, characteristics, logger)
        results = poll_results(session, quote_id, logger)

        offers = results.get("offers", [])
        if not offers:
            raise MissingPremiumException()

        annual_premium = float(offers[0]["annual_premium"])
        logger.info(f"Extracted premium: {annual_premium}")

        return {"fr_allianz": {0: annual_premium}}, payload

    except SessionExpiredException:
        logger.error("Session expired during scraping")
        raise

    except MissingPremiumException:
        raise ScraperException(
            "Missing premium.",
            exception_type="MISSING PREMIUM",
            payload=json.dumps(payload) if payload else None,
        )

    except ScraperException:
        raise

    except Exception as e:
        raise ScraperException(
            str(e),
            exception_type="REQUEST ERROR",
            payload=json.dumps(payload) if payload else None,
        )
