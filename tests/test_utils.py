"""Tests per le utility di parsing, cleaning e generazione dati."""

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from src.utils.cleaning import clean_digit_value, clean_premium
from src.utils.data_parser import extract_csrf_token, extract_price_with_regex
from src.utils.request_utils import generate_birthday, generate_dates


# ─── data_parser (invariati dalla Fase 1) ─────────────────────────────────────

def test_extract_price_euro():
    text = "Your premium is 1.234,56 € per year"
    price = extract_price_with_regex(text, currency="€")
    assert price == Decimal("1234.56")


def test_extract_price_dollar():
    text = "Price: $999.99"
    price = extract_price_with_regex(text, currency="$")
    assert price == Decimal("999.99")


def test_extract_price_not_found():
    text = "No price here"
    price = extract_price_with_regex(text)
    assert price is None


def test_extract_csrf_token():
    text = '<script>window.config = {"csrf_token":"abc123xyz"};</script>'
    token = extract_csrf_token(text)
    assert token == "abc123xyz"


def test_extract_csrf_token_not_found():
    text = "No token here"
    token = extract_csrf_token(text)
    assert token is None


# ─── clean_premium ────────────────────────────────────────────────────────────

def test_clean_premium_comma_decimal():
    """1.234,56 = formato europeo → 1234.56"""
    assert clean_premium("1.234,56") == 1234.56


def test_clean_premium_dot_decimal():
    """1,234.56 = formato anglosassone → 1234.56"""
    assert clean_premium("1,234.56") == 1234.56


def test_clean_premium_no_thousands():
    """999,99 → 999.99 (la virgola è decimale — nessun separatore migliaia)"""
    assert clean_premium("999,99") == 999.99


def test_clean_premium_integer():
    assert clean_premium("1234") == 1234.0


def test_clean_premium_with_currency():
    """Testo con simbolo valuta → viene pulito"""
    assert clean_premium("€ 450,00") == 450.0


def test_clean_premium_float_input():
    """Accetta anche float come string"""
    assert clean_premium("1499.0") == 1499.0


# ─── clean_digit_value ────────────────────────────────────────────────────────

def test_clean_digit_value_basic():
    assert clean_digit_value("SF 5") == 5


def test_clean_digit_value_text():
    assert clean_digit_value("3 anni") == 3


def test_clean_digit_value_no_number():
    assert clean_digit_value("no value") == 0


def test_clean_digit_value_custom_default():
    assert clean_digit_value("no value", default=99) == 99


# ─── generate_dates ───────────────────────────────────────────────────────────

def test_generate_dates_returns_two_dates():
    start, end = generate_dates()
    assert isinstance(start, date)
    assert isinstance(end, date)


def test_generate_dates_start_is_future():
    start, _ = generate_dates()
    assert start > date.today()


def test_generate_dates_start_approx_30_days():
    start, _ = generate_dates()
    delta = (start - date.today()).days
    assert 28 <= delta <= 34  # 30 giorni + eventuale aggiustamento weekend


def test_generate_dates_end_is_one_year_after():
    start, end = generate_dates()
    assert end.year == start.year + 1
    assert end.month == start.month or abs(end.month - start.month) <= 1


def test_generate_dates_no_weekend():
    start, end = generate_dates()
    assert start.weekday() < 5  # 0-4 = lunedì-venerdì
    assert end.weekday() < 5


# ─── generate_birthday ────────────────────────────────────────────────────────

def test_generate_birthday_correct_age():
    birthday = generate_birthday(35)
    today = date.today()
    age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
    assert abs(age - 35) <= 1  # tolleranza 1 anno per bordi


def test_generate_birthday_returns_date():
    assert isinstance(generate_birthday(25), date)


def test_generate_birthday_with_license_date():
    birthday = generate_birthday(30, license_date="2012-06-15")
    # La data di nascita deve precedere la data patente di almeno 18 anni
    license_year = 2012
    birth_year = birthday.year
    assert license_year - birth_year >= 18
