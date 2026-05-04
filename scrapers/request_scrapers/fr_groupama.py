"""Scraper FR Groupama — city lookup GET + POST tarifazione + monthly→annual.

- GET city da CAP, generate_birthday() + generate_dates() per dati dinamici
- POST tarif con payload JSON strutturato
- Risposta in prezzi mensili (montantMensuelHT) → moltiplicati ×12 per annuale
- bonus_malus cappato a 0.85 (soglia massima accettata dall'API)

Coverage mapping:
    0 → formula ECO (solo RC)
    8 → formula ESSENTIELLE (RC + garanzie estese)
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.utils.exceptions import MissingPremiumException, ScraperException
from src.utils.request_utils import create_random_session, generate_birthday, generate_dates

CITY_URL = "http://localhost:8765/providers/fr-groupama/city"
TARIF_URL = "http://localhost:8765/providers/fr-groupama/tarif"

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Origin": "https://www.groupama.fr",
    "organization": "GCA",
}


def get_city(session, zipcode: str) -> str:
    """Risolve la città dal codice postale via API Groupama."""
    response = session.get(CITY_URL, params={"zipcode": zipcode}, timeout=10)
    response.raise_for_status()
    result = response.json()["result"]
    if not result:
        raise ValueError(f"No city found for zipcode {zipcode}")
    return result[0]["localite"]


def get_premium(
    num_customer_age: str,
    bonus_malus: str,
    groupama_vehicle_id: str,
    car_registration_year: str,
    zipcode: str,
    coverage: int,
) -> tuple[dict, str]:
    """Estrae il premio Groupama FR per la formula selezionata.

    Args:
        num_customer_age: Età conducente come stringa ("35", "47", ...)
        bonus_malus: Coefficiente BM float come stringa ("0.70", "0.85", ...)
        groupama_vehicle_id: Identificatore veicolo nel sistema Groupama
        car_registration_year: Anno di prima immatricolazione ("2018", ...)
        zipcode: CAP residenza (5 cifre)
        coverage: 0 = formula ECO, 8 = formula ESSENTIELLE

    Returns:
        ({"fr_groupama": {coverage: annual_premium}}, payload_json)

    Raises:
        ScraperException: Se nessun premio trovato o errore HTTP.
    """
    json_data, response = None, None

    try:
        session = create_random_session("fr")
        session.headers.update(HEADERS)

        start_date, _ = generate_dates()

        age = int(round(float(num_customer_age)))
        birth_date_obj = generate_birthday(age)
        birth_date = birth_date_obj.strftime("%Y-%m-%d")
        license_date = birth_date_obj.replace(year=birth_date_obj.year + 18).strftime("%Y-%m-%d")

        # Groupama cappa il bonus-malus a 0.85
        bm = min(float(bonus_malus), 0.85)

        reg_year = str(int(float(car_registration_year)))
        city = get_city(session, zipcode)

        json_data = {
            "crossDevisOrigine": "AUTO",
            "modulationTarifaire": {},
            "auto": {
                "conducteurs": [
                    {
                        "dateNaissance": birth_date,
                        "type": "PRINCIPAL",
                        "profession": "COMMERCANT",
                        "dateObtentionPermis": license_date,
                        "antecedents": {
                            "coefficientBonusMalus": bm,
                            "nombreMoisSansAssurance36Mois": "NOMBRE_MOIS_0",
                        },
                    }
                ],
                "garanties": {
                    "dateEffet": start_date.isoformat(),
                    "formules": ["ECO", "ESSENTIELLE", "CONFORT"],
                    "franchises": {},
                    "options": {},
                    "ancienneteContratActuel": "SANS_CONTRAT",
                },
                "vehicule": {
                    "codeIdentifiant": groupama_vehicle_id,
                    "datePremiereMiseEnCirculation": f"{reg_year}-01-01",
                    "dateAchat": f"{reg_year}-01-01",
                    "stationnement": {
                        "adresse": {
                            "codePostal": zipcode,
                            "libelleCommune": city,
                        },
                        "type": "BOX_OU_GARAGE",
                    },
                    "usage": "DEPLACEMENTS_PRIVES_TRAJETS_DOMICILE_TRAVAIL",
                    "indicConduiteExclusive": True,
                },
            },
        }

        response = session.post(TARIF_URL, json=json_data, timeout=15)
        response.raise_for_status()

        auto_data = response.json()["data"]["auto"]

        if coverage == 0:
            formula_label = "ECO"
        else:
            formula_label = "ESSENTIELLE"

        offer = next(
            (o for o in auto_data if o["libelleFormule"] == formula_label),
            None,
        )

        if not offer:
            raise MissingPremiumException()

        monthly = float(offer["montantMensuelHT"])
        annual_premium = round(monthly * 12, 2)

        if not annual_premium:
            raise MissingPremiumException()

        return {"fr_groupama": {coverage: annual_premium}}, json.dumps(json_data)

    except MissingPremiumException:
        raise ScraperException(
            "Missing premium.",
            exception_type="MISSING PREMIUM",
            payload=json.dumps(json_data) if json_data else None,
            headers=dict(HEADERS),
            response=getattr(response, "text", None),
        )
    except Exception as e:
        raise ScraperException(
            str(e),
            exception_type="REQUEST ERROR",
            payload=json.dumps(json_data) if json_data else None,
            headers=dict(HEADERS),
            response=getattr(response, "text", None),
        )
