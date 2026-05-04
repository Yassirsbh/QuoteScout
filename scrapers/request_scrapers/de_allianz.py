"""Scraper DE Allianz — API REST con JWT hardcoded + dual POST (MTPL + MOD).

- JWT hardcoded nell'header (token emesso in fase di onboarding API)
- Due richieste separate: HAFTPFLICHT (MTPL) e VOLLKASKO (MOD)
- Mapping numerico bonus-malus: "3" → "THREE", "5" → "FIVE", etc.
- Return format: ({"de_allianz": {coverage_int: premium_float}}, payload_str)

Coverage mapping:
    0  → MTPL BASIS
    5  → MTPL IDEAL
    6  → MTPL PREMIUM
    8  → VOLLKASKO KLASSIK
    9  → VOLLKASKO KOMFORT
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.utils.cleaning import clean_premium
from src.utils.exceptions import MissingPremiumException, ScraperException
from src.utils.request_utils import create_random_session, generate_dates

API_URL = "http://localhost:8765/providers/de-allianz/offers"

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    # JWT hardcoded — in produzione viene aggiornato periodicamente dall'onboarding
    "X-Kraft-Business-JWT": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.portfolio-demo.sig",
}

NUM_TO_WORD = {
    str(i): word for i, word in enumerate([
        "ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT",
        "NINE", "TEN", "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN",
        "SIXTEEN", "SEVENTEEN", "EIGHTEEN", "NINETEEN", "TWENTY", "TWENTYONE",
        "TWENTYTWO", "TWENTYTHREE", "TWENTYFOUR", "TWENTYFIVE", "TWENTYSIX",
        "TWENTYSEVEN", "TWENTYEIGHT", "TWENTYNINE", "THIRTY", "THIRTYONE",
        "THIRTYTWO", "THIRTYTHREE", "THIRTYFOUR", "THIRTYFIVE",
    ])
}


def build_payload(
    hsn: str,
    tsn: str,
    bonus_malus: str,
    zipcode: str,
    birthdate: str,
    license_date: str,
    annual_mileage: str,
    coverage: str,
    user_agent: str,
) -> dict:
    """Costruisce il payload JSON per la richiesta Allianz DE.

    Args:
        hsn: Hersteller-Schlüsselnummer (codice produttore)
        tsn: Typschlüsselnummer (codice tipo)
        bonus_malus: Classe SF come stringa ("3", "5", "10", ...)
        zipcode: CAP residenza (5 cifre, zero-padded)
        birthdate: Data nascita "YYYY-MM-DD"
        license_date: Data conseguimento patente "YYYY-MM-DD"
        annual_mileage: Percorrenza annua in km
        coverage: "HAFTPFLICHT" o "VOLLKASKO"
        user_agent: UA della sessione corrente
    """
    start_date, _ = generate_dates()
    bm_word = NUM_TO_WORD.get(str(bonus_malus), "ZERO")
    zipcode = str(zipcode).zfill(5)

    return {
        "hsn": hsn,
        "tsn": tsn,
        "zipcode": zipcode,
        "birthdate": birthdate,
        "licenseDate": license_date,
        "annualMileage": int(annual_mileage),
        "bonusMalusClass": bm_word,
        "insuranceStartDate": start_date.isoformat(),
        "coverage": coverage,
        "vehicleFinancing": "EIGENFINANZIERT",
        "vehicleUse": "PRIVAT",
        "additionalDrivers": "KEINE",
        "parkingType": "STRASSE",
        "userAgent": user_agent,
    }


def _extract_mtpl_prices(offers: list) -> tuple:
    """Estrae premi MTPL (HAFTPFLICHT) dalle offer JAEHRLICH."""
    p_basis = p_ideal = p_premium = None
    for offer in offers:
        variante = offer.get("variante", {})
        if variante.get("zahlungsperiode") != "JAEHRLICH":
            continue
        produkt = variante.get("produkt", "")
        preis = offer.get("preis")
        if produkt == "BASIS":
            p_basis = clean_premium(str(preis))
        elif produkt == "IDEAL":
            p_ideal = clean_premium(str(preis))
        elif produkt == "PREMIUM":
            p_premium = clean_premium(str(preis))
    return p_basis, p_ideal, p_premium


def _extract_mod_prices(offers: list) -> tuple:
    """Estrae premi MOD (VOLLKASKO) dalle offer JAEHRLICH."""
    p_klassik = p_komfort = None
    for offer in offers:
        variante = offer.get("variante", {})
        if variante.get("zahlungsperiode") != "JAEHRLICH":
            continue
        produkt = variante.get("produkt", "")
        preis = offer.get("preis")
        if produkt == "VOLLKASKO_KLASSIK":
            p_klassik = clean_premium(str(preis))
        elif produkt == "VOLLKASKO_KOMFORT":
            p_komfort = clean_premium(str(preis))
    return p_klassik, p_komfort


def get_premium(
    hsn: str,
    tsn: str,
    bonus_malus: str,
    zipcode: str,
    birthdate: str,
    license_date: str,
    annual_mileage: str,
) -> tuple[dict, str]:
    """Estrae premi Allianz DE via dual POST (HAFTPFLICHT + VOLLKASKO).

    Args:
        hsn: Hersteller-Schlüsselnummer
        tsn: Typschlüsselnummer
        bonus_malus: Classe SF ("0"–"35")
        zipcode: CAP residenza
        birthdate: "YYYY-MM-DD"
        license_date: "YYYY-MM-DD"
        annual_mileage: Percorrenza annua in km (es. "12000")

    Returns:
        ({"de_allianz": {0: basis, 5: ideal, 6: premium, 8: klassik, 9: komfort}}, payload_json)

    Raises:
        ScraperException: Se nessun premio trovato o errore HTTP.
    """
    payload, response = None, None

    try:
        session = create_random_session("de")
        session.headers.update(HEADERS)
        user_agent = session.headers.get("User-Agent", "")

        # ── POST 1: HAFTPFLICHT (MTPL) ─────────────────────────────────────
        payload = build_payload(
            hsn, tsn, bonus_malus, zipcode, birthdate,
            license_date, annual_mileage, "HAFTPFLICHT", user_agent,
        )
        response = session.post(API_URL, json=payload, timeout=15)
        response.raise_for_status()

        data = response.json()
        p_basis, p_ideal, p_premium = _extract_mtpl_prices(data.get("offers", []))

        # ── POST 2: VOLLKASKO (MOD) ────────────────────────────────────────
        payload_mod = build_payload(
            hsn, tsn, bonus_malus, zipcode, birthdate,
            license_date, annual_mileage, "VOLLKASKO", user_agent,
        )
        response = session.post(API_URL, json=payload_mod, timeout=15)
        response.raise_for_status()

        data_mod = response.json()
        p_klassik, p_komfort = _extract_mod_prices(data_mod.get("offers", []))

        if not any([p_basis, p_ideal, p_premium, p_klassik, p_komfort]):
            raise MissingPremiumException()

        premiums: dict[int, float] = {}
        if p_basis is not None:
            premiums[0] = p_basis
        if p_ideal is not None:
            premiums[5] = p_ideal
        if p_premium is not None:
            premiums[6] = p_premium
        if p_klassik is not None:
            premiums[8] = p_klassik
        if p_komfort is not None:
            premiums[9] = p_komfort

        return {"de_allianz": premiums}, json.dumps(payload)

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
