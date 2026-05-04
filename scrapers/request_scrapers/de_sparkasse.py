"""Scraper DE Sparkasse — single POST, risposta con prodotti nominati.

Pattern: richiesta semplice diretta all'API preventivi.
- Single POST con payload JSON
- Risposta: array di prodotti con nome e premio annuale
- Nessuna autenticazione aggiuntiva (API pubblica nella simulazione)

Coverage mapping:
    0 → prodotto BASIS (solo RC)
    5 → prodotto KOMFORT (RC + kasko parziale)
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.utils.cleaning import clean_premium
from src.utils.exceptions import MissingPremiumException, ScraperException
from src.utils.request_utils import create_random_session, generate_dates

API_URL = "http://localhost:8765/providers/de-sparkasse/quote"

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def build_payload(
    hsn: str,
    tsn: str,
    zipcode: str,
    bonus_malus: str,
    birthdate: str,
    annual_mileage: str,
) -> dict:
    """Costruisce il payload per la richiesta Sparkasse DE."""
    start_date, _ = generate_dates()
    return {
        "hsn": hsn,
        "tsn": tsn,
        "zipcode": str(zipcode).zfill(5),
        "bonusMalusClass": int(bonus_malus),
        "birthdate": birthdate,
        "annualMileage": int(annual_mileage),
        "insuranceStartDate": start_date.isoformat(),
        "vehicleUse": "PRIVAT",
        "parkingType": "STRASSE",
    }


def get_premium(
    hsn: str,
    tsn: str,
    zipcode: str,
    bonus_malus: str,
    birthdate: str,
    annual_mileage: str,
) -> tuple[dict, str]:
    """Estrae i premi Sparkasse DE tramite single POST.

    Args:
        hsn: Hersteller-Schlüsselnummer
        tsn: Typschlüsselnummer
        zipcode: CAP residenza (5 cifre)
        bonus_malus: Classe SF ("0"–"35")
        birthdate: "YYYY-MM-DD"
        annual_mileage: Percorrenza annua in km ("12000", ...)

    Returns:
        ({"de_sparkasse": {0: basis_premium, 5: komfort_premium}}, payload_json)

    Raises:
        ScraperException: Se nessun premio trovato o errore HTTP.
    """
    payload, response = None, None

    try:
        session = create_random_session("de")
        session.headers.update(HEADERS)

        payload = build_payload(hsn, tsn, zipcode, bonus_malus, birthdate, annual_mileage)
        response = session.post(API_URL, json=payload, verify=False, timeout=15)
        response.raise_for_status()

        products = response.json().get("products", [])
        if not products:
            raise MissingPremiumException()

        premiums: dict[int, float] = {}
        for product in products:
            name = product.get("name", "")
            price = product.get("annual_premium")
            if price is None:
                continue
            if name == "BASIS":
                premiums[0] = clean_premium(str(price))
            elif name == "KOMFORT":
                premiums[5] = clean_premium(str(price))

        if not premiums:
            raise MissingPremiumException()

        return {"de_sparkasse": premiums}, json.dumps(payload)

    except MissingPremiumException:
        raise ScraperException(
            "Missing premium.",
            exception_type="MISSING PREMIUM",
            payload=json.dumps(payload) if payload else None,
            headers=dict(HEADERS),
            response=getattr(response, "text", None),
        )
    except Exception as e:
        raise ScraperException(
            str(e),
            exception_type="REQUEST ERROR",
            payload=json.dumps(payload) if payload else None,
            headers=dict(HEADERS),
            response=getattr(response, "text", None),
        )
