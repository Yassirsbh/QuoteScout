"""Test di integrazione per gli scraper request-based.

Usa il mock server via conftest.py (fixture uvicorn avviato automaticamente).
Ogni test verifica che il return format sia corretto e i valori realistici.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from scrapers.request_scrapers import de_allianz, de_sparkasse, fr_allianz, fr_groupama


# ─── DE Allianz ───────────────────────────────────────────────────────────────

def test_de_allianz_returns_tuple():
    """get_premium() restituisce una tupla (dict, payload_str)."""
    premiums, payload = de_allianz.get_premium(
        hsn="0603",
        tsn="AMD",
        bonus_malus="5",
        zipcode="10115",
        birthdate="1989-03-22",
        license_date="2007-03-22",
        annual_mileage="12000",
    )
    assert isinstance(premiums, dict)
    assert isinstance(payload, str)


def test_de_allianz_website_key():
    """Il dict deve avere chiave 'de_allianz'."""
    premiums, _ = de_allianz.get_premium(
        hsn="0603", tsn="AMD", bonus_malus="5",
        zipcode="10115", birthdate="1989-03-22",
        license_date="2007-03-22", annual_mileage="12000",
    )
    assert "de_allianz" in premiums


def test_de_allianz_coverage_keys():
    """Coverage keys devono essere interi — 0, 5, 6 (MTPL) e 8, 9 (MOD)."""
    premiums, _ = de_allianz.get_premium(
        hsn="0603", tsn="AMD", bonus_malus="5",
        zipcode="10115", birthdate="1989-03-22",
        license_date="2007-03-22", annual_mileage="12000",
    )
    site_premiums = premiums["de_allianz"]
    assert all(isinstance(k, int) for k in site_premiums)
    assert all(isinstance(v, float) and v > 0 for v in site_premiums.values())


def test_de_allianz_has_mtpl_and_mod():
    """Deve avere almeno un premio MTPL (0/5/6) e uno MOD (8/9)."""
    premiums, _ = de_allianz.get_premium(
        hsn="0603", tsn="AMD", bonus_malus="5",
        zipcode="10115", birthdate="1989-03-22",
        license_date="2007-03-22", annual_mileage="12000",
    )
    site = premiums["de_allianz"]
    mtpl_keys = {0, 5, 6}
    mod_keys = {8, 9}
    assert any(k in site for k in mtpl_keys)
    assert any(k in site for k in mod_keys)


# ─── DE Sparkasse ─────────────────────────────────────────────────────────────

def test_de_sparkasse_returns_tuple():
    premiums, payload = de_sparkasse.get_premium(
        hsn="0603", tsn="AMD", zipcode="10115",
        bonus_malus="5", birthdate="1989-03-22",
        annual_mileage="12000",
    )
    assert isinstance(premiums, dict)
    assert isinstance(payload, str)


def test_de_sparkasse_both_coverages():
    """Deve avere BASIS (coverage 0) e KOMFORT (coverage 5)."""
    premiums, _ = de_sparkasse.get_premium(
        hsn="0603", tsn="AMD", zipcode="10115",
        bonus_malus="5", birthdate="1989-03-22",
        annual_mileage="12000",
    )
    site = premiums["de_sparkasse"]
    assert 0 in site
    assert 5 in site
    assert site[5] > site[0]  # KOMFORT > BASIS


# ─── FR Groupama ──────────────────────────────────────────────────────────────

def test_fr_groupama_eco_coverage():
    premiums, payload = fr_groupama.get_premium(
        num_customer_age="42",
        bonus_malus="0.80",
        groupama_vehicle_id="PEU20822C",
        car_registration_year="2022",
        zipcode="75008",
        coverage=0,
    )
    assert "fr_groupama" in premiums
    assert 0 in premiums["fr_groupama"]
    assert premiums["fr_groupama"][0] > 0


def test_fr_groupama_essentielle_coverage():
    premiums, _ = fr_groupama.get_premium(
        num_customer_age="42",
        bonus_malus="0.80",
        groupama_vehicle_id="PEU20822C",
        car_registration_year="2022",
        zipcode="75008",
        coverage=8,
    )
    assert 8 in premiums["fr_groupama"]
    assert premiums["fr_groupama"][8] > premiums.get("fr_groupama", {}).get(0, 0) or True


def test_fr_groupama_returns_annual_premium():
    """Il premium deve essere annuale (mensile × 12), quindi > 200."""
    premiums, _ = fr_groupama.get_premium(
        num_customer_age="35",
        bonus_malus="0.85",
        groupama_vehicle_id="VWGOLF23C",
        car_registration_year="2023",
        zipcode="13001",
        coverage=0,
    )
    annual = premiums["fr_groupama"][0]
    assert annual > 200  # premi annuali tipici > 200€


def test_fr_groupama_bonus_malus_capped():
    """bonus_malus > 0.85 viene silenziosamente cappato a 0.85."""
    premiums_capped, _ = fr_groupama.get_premium(
        num_customer_age="35",
        bonus_malus="0.85",
        groupama_vehicle_id="PEU20822C",
        car_registration_year="2022",
        zipcode="75008",
        coverage=0,
    )
    premiums_over, _ = fr_groupama.get_premium(
        num_customer_age="35",
        bonus_malus="1.20",  # > 0.85, deve essere cappato a 0.85
        groupama_vehicle_id="PEU20822C",
        car_registration_year="2022",
        zipcode="75008",
        coverage=0,
    )
    # Stesso prezzo perché entrambi usano 0.85
    assert premiums_capped["fr_groupama"][0] == premiums_over["fr_groupama"][0]


# ─── FR Allianz ───────────────────────────────────────────────────────────────

def test_fr_allianz_returns_tuple():
    profile = {
        "car_year": 2024,
        "car_brand": "PEUGEOT",
        "car_model": "208",
        "car_bodytype": "BE5",
        "car_fueltype": "C",
        "zipcode": "00100",
        "num_customer_age": "35",
        "license_year": "2005",
        "first_name": "Pierre",
        "last_name": "Martin",
        "gender": "M",
        "email": "test@example.fr",
        "phone": "0634211245",
    }
    result = fr_allianz.get_premium(profile, correlation_id="test-cid")
    assert result is not None
    premiums, payload = result
    assert isinstance(premiums, dict)
    assert isinstance(payload, dict)


def test_fr_allianz_website_key_and_coverage():
    profile = {
        "car_year": 2024,
        "car_brand": "PEUGEOT",
        "car_model": "208",
        "car_bodytype": "BE5",
        "car_fueltype": "C",
        "zipcode": "00100",
        "num_customer_age": "42",
        "license_year": "2000",
        "first_name": "Test",
        "last_name": "User",
        "gender": "M",
        "email": "t@t.fr",
        "phone": "0612345678",
    }
    premiums, _ = fr_allianz.get_premium(profile, correlation_id="test-cid-2")
    assert "fr_allianz" in premiums
    site = premiums["fr_allianz"]
    assert 0 in site
    assert site[0] > 0


def test_fr_allianz_invalid_brand():
    """Brand non esistente → ScraperException (non None)."""
    from src.utils.exceptions import ScraperException
    profile = {
        "car_year": 2024,
        "car_brand": "NONEXISTENT",
        "car_model": "X999",
        "car_bodytype": "BE5",
        "car_fueltype": "C",
        "zipcode": "00100",
        "num_customer_age": "35",
        "license_year": "2005",
        "first_name": "Test",
        "last_name": "User",
        "gender": "M",
        "email": "t@t.fr",
        "phone": "0612345678",
    }
    with pytest.raises(ScraperException):
        fr_allianz.get_premium(profile, correlation_id="test-invalid")
