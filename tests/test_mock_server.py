"""Tests for mock server endpoints."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from mock_server.main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_session_start():
    response = client.post("/api/v1/session/start")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "OK"
    assert "csrf_token" in data


def test_vehicle_brands():
    response = client.get("/api/v1/vehicles/brands?build_year=2024")
    assert response.status_code == 200
    brands = response.json()
    assert len(brands) > 0
    assert any(b["code"] == "PEUGEOT" for b in brands)


def test_vehicle_models():
    response = client.get("/api/v1/vehicles/models?build_year=2024&brand=PEUGEOT")
    assert response.status_code == 200
    models = response.json()
    assert any(m["code"] == "208" for m in models)


def test_location_lookup():
    response = client.get("/api/v1/locations/zipcode/00100")
    assert response.status_code == 200
    data = response.json()
    assert data["city"] == "Roma"
    assert data["country"] == "IT"


def test_quote_submission():
    session_resp = client.post("/api/v1/session/start")
    csrf = session_resp.json()["csrf_token"]
    cookies = session_resp.cookies

    payload = {
        "vehicle_year": 2024,
        "vehicle_brand": "PEUGEOT",
        "vehicle_model": "208",
        "birth_date": "1985-05-15",
    }
    response = client.post(
        "/api/v1/quotes/submit",
        json=payload,
        headers={"X-XSRF-TOKEN": csrf},
        cookies=cookies,
    )
    assert response.status_code == 200
    data = response.json()
    assert "quote_id" in data


def test_quote_results():
    session_resp = client.post("/api/v1/session/start")
    csrf = session_resp.json()["csrf_token"]
    cookies = session_resp.cookies

    payload = {"vehicle_year": 2024, "vehicle_brand": "PEUGEOT", "vehicle_model": "208", "birth_date": "1985-05-15"}
    submit_resp = client.post(
        "/api/v1/quotes/submit",
        json=payload,
        headers={"X-XSRF-TOKEN": csrf},
        cookies=cookies,
    )
    quote_id = submit_resp.json()["quote_id"]

    response = client.get(f"/api/v1/quotes/results/{quote_id}", cookies=cookies)
    assert response.status_code == 200

    time.sleep(2.5)

    response = client.get(f"/api/v1/quotes/results/{quote_id}", cookies=cookies)
    data = response.json()
    assert data["status"] == "completed"
    assert len(data["offers"]) == 3


# ─── Provider Endpoints ───────────────────────────────────────────────────────

def test_de_allianz_offers_haftpflicht():
    """POST /providers/de-allianz/offers — HAFTPFLICHT restituisce offerte JAEHRLICH."""
    payload = {
        "hsn": "0603",
        "tsn": "AMD",
        "zipcode": "10115",
        "bonusMalusClass": "FIVE",
        "coverage": "HAFTPFLICHT",
        "birthdate": "1989-03-22",
        "licenseDate": "2007-03-22",
        "annualMileage": 12000,
    }
    response = client.post(
        "/providers/de-allianz/offers",
        json=payload,
        headers={"X-Kraft-Business-JWT": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.portfolio-demo.sig"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "offers" in data
    jaehrlich = [o for o in data["offers"] if o["variante"]["zahlungsperiode"] == "JAEHRLICH"]
    assert len(jaehrlich) >= 2


def test_de_allianz_offers_vollkasko():
    """POST /providers/de-allianz/offers — VOLLKASKO restituisce offerte kasko."""
    payload = {"hsn": "0603", "tsn": "AMD", "zipcode": "10115", "coverage": "VOLLKASKO"}
    response = client.post(
        "/providers/de-allianz/offers",
        json=payload,
        headers={"X-Kraft-Business-JWT": "any-jwt-token"},
    )
    assert response.status_code == 200
    products = [o["variante"]["produkt"] for o in response.json()["offers"]]
    assert any("VOLLKASKO" in p for p in products)


def test_de_allianz_offers_missing_jwt():
    """Senza JWT header → 401."""
    response = client.post("/providers/de-allianz/offers", json={})
    assert response.status_code == 401


def test_fr_groupama_city_lookup():
    """GET /providers/fr-groupama/city?zipcode=75008 → Paris."""
    response = client.get("/providers/fr-groupama/city?zipcode=75008")
    assert response.status_code == 200
    data = response.json()
    assert "result" in data
    assert len(data["result"]) > 0
    assert "localite" in data["result"][0]


def test_fr_groupama_tarif():
    """POST /providers/fr-groupama/tarif → premi mensili per formula."""
    payload = {
        "auto": {
            "conducteurs": [
                {
                    "dateNaissance": "1982-04-18",
                    "type": "PRINCIPAL",
                    "antecedents": {"coefficientBonusMalus": 0.80},
                }
            ],
            "garanties": {"dateEffet": "2025-06-01", "formules": ["ECO", "ESSENTIELLE"]},
            "vehicule": {
                "codeIdentifiant": "PEU20822C",
                "stationnement": {"adresse": {"codePostal": "75008", "libelleCommune": "Paris"}},
            },
        }
    }
    response = client.post("/providers/fr-groupama/tarif", json=payload)
    assert response.status_code == 200
    data = response.json()
    formules = [o["libelleFormule"] for o in data["data"]["auto"]]
    assert "ECO" in formules
    assert "ESSENTIELLE" in formules
    for offer in data["data"]["auto"]:
        assert offer["montantMensuelHT"] > 0


def test_de_sparkasse_quote():
    """POST /providers/de-sparkasse/quote → prodotti BASIS e KOMFORT."""
    payload = {
        "hsn": "0603",
        "tsn": "AMD",
        "zipcode": "10115",
        "bonusMalusClass": 5,
        "birthdate": "1989-03-22",
        "annualMileage": 12000,
    }
    response = client.post("/providers/de-sparkasse/quote", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "products" in data
    names = [p["name"] for p in data["products"]]
    assert "BASIS" in names
    assert "KOMFORT" in names
    for product in data["products"]:
        assert product["annual_premium"] > 0


def test_de_sparkasse_prices_deterministic():
    """Stessa input → stesso prezzo (prezzi deterministici basati su seed)."""
    payload = {"hsn": "0603", "tsn": "AMD", "zipcode": "10115", "bonusMalusClass": 5}
    r1 = client.post("/providers/de-sparkasse/quote", json=payload).json()
    r2 = client.post("/providers/de-sparkasse/quote", json=payload).json()
    assert r1["products"][0]["annual_premium"] == r2["products"][0]["annual_premium"]
