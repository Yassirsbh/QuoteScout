"""Location lookup router."""

from fastapi import APIRouter, HTTPException

router = APIRouter()

ZIP_DB = {
    # Italy
    "00100": {"city": "Roma", "province": "RM", "region": "Lazio", "country": "IT"},
    "20121": {"city": "Milano", "province": "MI", "region": "Lombardia", "country": "IT"},
    "80121": {"city": "Napoli", "province": "NA", "region": "Campania", "country": "IT"},
    "10121": {"city": "Torino", "province": "TO", "region": "Piemonte", "country": "IT"},
    "40121": {"city": "Bologna", "province": "BO", "region": "Emilia-Romagna", "country": "IT"},
    "50121": {"city": "Firenze", "province": "FI", "region": "Toscana", "country": "IT"},
    "16121": {"city": "Genova", "province": "GE", "region": "Liguria", "country": "IT"},
    "34121": {"city": "Trieste", "province": "TS", "region": "Friuli-Venezia Giulia", "country": "IT"},
    "63100": {"city": "Ascoli Piceno", "province": "AP", "region": "Marche", "country": "IT"},
    "27100": {"city": "Pavia", "province": "PV", "region": "Lombardia", "country": "IT"},
    # France
    "75008": {"city": "Paris", "province": "75", "region": "Île-de-France", "country": "FR"},
    "75001": {"city": "Paris", "province": "75", "region": "Île-de-France", "country": "FR"},
    "69001": {"city": "Lyon", "province": "69", "region": "Auvergne-Rhône-Alpes", "country": "FR"},
    "13001": {"city": "Marseille", "province": "13", "region": "Provence-Alpes-Côte d'Azur", "country": "FR"},
    # Germany
    "10115": {"city": "Berlin", "province": "BE", "region": "Berlin", "country": "DE"},
    "80331": {"city": "München", "province": "BY", "region": "Bayern", "country": "DE"},
    "60311": {"city": "Frankfurt am Main", "province": "HE", "region": "Hessen", "country": "DE"},
    "20095": {"city": "Hamburg", "province": "HH", "region": "Hamburg", "country": "DE"},
}


@router.get("/locations/zipcode/{zipcode}")
async def get_city_from_zip(zipcode: str):
    """Get city information from Italian zipcode."""
    city_info = ZIP_DB.get(zipcode)
    if not city_info:
        raise HTTPException(status_code=404, detail=f"Zipcode {zipcode} not found")
    return {
        "zipcode": zipcode,
        "city": city_info["city"],
        "province": city_info["province"],
        "region": city_info["region"],
        "country": city_info.get("country", "IT"),
    }
