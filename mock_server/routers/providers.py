"""Provider-specific API endpoints — simula diversi portali assicurativi.

Ogni provider ha il proprio pattern di autenticazione e risposta:
- DE Allianz: JWT header + dual POST (HAFTPFLICHT + VOLLKASKO)
- FR Groupama: city lookup GET + POST tarifazione (prezzi mensili)
- DE Sparkasse: single POST, risposta con prodotti nominati

I prezzi sono deterministici (stessa input → stesso output) basati
su un seed derivato dal payload, per coerenza tra test e runs manuali.
"""

import hashlib
import json
import random

from fastapi import APIRouter, HTTPException, Request

router = APIRouter()

CITY_MAP = {
    "10": "Berlin",
    "20": "Hamburg",
    "30": "Hannover",
    "40": "Düsseldorf",
    "50": "Cologne",
    "60": "Frankfurt",
    "70": "Stuttgart",
    "80": "Munich",
    "90": "Nuremberg",
    "75": "Paris",
    "69": "Lyon",
    "13": "Marseille",
    "31": "Toulouse",
    "33": "Bordeaux",
}


def _seeded_price(seed: str, base: float, spread: float = 0.3) -> float:
    """Genera un prezzo deterministico basato su un seed.

    Stessa input → stesso prezzo, ma con variazione realistica (+/- spread*base).
    """
    h = int(hashlib.md5(seed.encode()).hexdigest()[:8], 16)
    rng = random.Random(h)
    variation = rng.uniform(1 - spread, 1 + spread)
    return round(base * variation, 2)


# ─── DE ALLIANZ ──────────────────────────────────────────────────────────────

@router.post("/de-allianz/offers")
async def de_allianz_offers(request: Request):
    """Simula l'API Allianz DE — richiede JWT nell'header.

    Accetta HAFTPFLICHT (MTPL) o VOLLKASKO (MOD) e restituisce
    una lista di offer con variante prodotto e prezzo annuale.
    """
    jwt_header = request.headers.get("X-Kraft-Business-JWT", "")
    if not jwt_header:
        raise HTTPException(status_code=401, detail="Missing X-Kraft-Business-JWT header")

    body = await request.json()
    coverage = body.get("coverage", "HAFTPFLICHT")
    seed = f"de_allianz_{body.get('hsn', '')}_{body.get('tsn', '')}_{body.get('zipcode', '')}_{coverage}"

    if coverage == "HAFTPFLICHT":
        offers = [
            {
                "variante": {"produkt": "IDEAL", "zahlungsperiode": "JAEHRLICH"},
                "preis": _seeded_price(seed + "_IDEAL", 520.0),
            },
            {
                "variante": {"produkt": "PREMIUM", "zahlungsperiode": "JAEHRLICH"},
                "preis": _seeded_price(seed + "_PREMIUM", 620.0),
            },
            {
                "variante": {"produkt": "BASIS", "zahlungsperiode": "JAEHRLICH"},
                "preis": _seeded_price(seed + "_BASIS", 420.0),
            },
            {
                "variante": {"produkt": "IDEAL", "zahlungsperiode": "MONATLICH"},
                "preis": _seeded_price(seed + "_IDEAL_M", 48.0),
            },
        ]
    else:  # VOLLKASKO
        offers = [
            {
                "variante": {"produkt": "VOLLKASKO_KOMFORT", "zahlungsperiode": "JAEHRLICH"},
                "preis": _seeded_price(seed + "_VK_K", 890.0),
            },
            {
                "variante": {"produkt": "VOLLKASKO_KLASSIK", "zahlungsperiode": "JAEHRLICH"},
                "preis": _seeded_price(seed + "_VK_KL", 760.0),
            },
            {
                "variante": {"produkt": "TEILKASKO", "zahlungsperiode": "JAEHRLICH"},
                "preis": _seeded_price(seed + "_TK", 310.0),
            },
        ]

    return {"offers": offers}


# ─── FR GROUPAMA ─────────────────────────────────────────────────────────────

@router.get("/fr-groupama/city")
async def fr_groupama_city(zipcode: str):
    """Lookup città da CAP — replica l'endpoint Groupama FR."""
    if not zipcode:
        raise HTTPException(status_code=400, detail="zipcode is required")

    prefix = zipcode[:2]
    city = CITY_MAP.get(prefix, "Lyon")
    return {"result": [{"localite": city}]}


@router.post("/fr-groupama/tarif")
async def fr_groupama_tarif(request: Request):
    """Calcolo tariffa Groupama FR — restituisce premi mensili per formula.

    Formule: ECO (sola RC), ESSENTIELLE (RC + estese), CONFORT (tutti rischi).
    Il caller converte il prezzo mensile in annuale (*12).
    """
    body = await request.json()

    auto = body.get("auto", {})
    vehicule = auto.get("vehicule", {})
    conducteurs = auto.get("conducteurs", [{}])

    vehicle_id = vehicule.get("codeIdentifiant", "")
    zipcode = vehicule.get("stationnement", {}).get("adresse", {}).get("codePostal", "")
    bonus_malus = conducteurs[0].get("antecedents", {}).get("coefficientBonusMalus", 0.85) if conducteurs else 0.85

    seed = f"fr_groupama_{vehicle_id}_{zipcode}_{bonus_malus}"

    eco_price = _seeded_price(seed + "_ECO", 42.0)
    essentielle_price = _seeded_price(seed + "_ESS", 58.0)
    confort_price = _seeded_price(seed + "_CONF", 74.0)

    return {
        "data": {
            "auto": [
                {"libelleFormule": "ECO", "montantMensuelHT": eco_price},
                {"libelleFormule": "ESSENTIELLE", "montantMensuelHT": essentielle_price},
                {"libelleFormule": "CONFORT", "montantMensuelHT": confort_price},
            ]
        }
    }


# ─── DE SPARKASSE ─────────────────────────────────────────────────────────────

@router.post("/de-sparkasse/quote")
async def de_sparkasse_quote(request: Request):
    """Preventivo Sparkasse Versicherung DE — single POST, due prodotti.

    Prodotti:
    - BASIS: copertura base (solo RC)
    - KOMFORT: copertura ampliata (RC + kasko parziale)
    """
    body = await request.json()
    seed = f"de_sparkasse_{body.get('hsn', '')}_{body.get('tsn', '')}_{body.get('zipcode', '')}"

    return {
        "products": [
            {
                "name": "BASIS",
                "description": "Kfz-Haftpflichtversicherung",
                "annual_premium": _seeded_price(seed + "_BASIS", 380.0),
            },
            {
                "name": "KOMFORT",
                "description": "Kfz-Haftpflicht + Teilkasko",
                "annual_premium": _seeded_price(seed + "_KOMFORT", 560.0),
            },
        ]
    }
