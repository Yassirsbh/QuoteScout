"""Data parsing utilities for JSON, HTML, and text extraction."""

import re
import json
from decimal import Decimal
from bs4 import BeautifulSoup


def extract_json_from_script(html: str, script_id: str) -> dict | None:
    """Extract JSON data from a <script> tag by ID."""
    soup = BeautifulSoup(html, "html.parser")
    script = soup.find("script", {"id": script_id})
    if not script or not script.string:
        return None
    try:
        return json.loads(script.string)
    except json.JSONDecodeError:
        return None


def extract_price_with_regex(text: str, currency: str = "€") -> Decimal | None:
    """Extract a price value from text using regex.

    Handles both suffix format (1.234,56 €) and prefix format ($999.99).
    """
    escaped = re.escape(currency)
    # Try suffix first (e.g. "1.234,56 €"), then prefix (e.g. "$999.99")
    suffix_pattern = rf"([\d.,]+)\s*{escaped}"
    prefix_pattern = rf"{escaped}\s*([\d.,]+)"

    match = re.search(suffix_pattern, text) or re.search(prefix_pattern, text)
    if not match:
        return None

    price_str = match.group(1)
    if "," in price_str and "." in price_str:
        # Both separators: determine which is decimal
        if price_str.rfind(",") > price_str.rfind("."):
            # European: 1.234,56
            price_str = price_str.replace(".", "").replace(",", ".")
        else:
            # US: 1,234.56
            price_str = price_str.replace(",", "")
    elif "," in price_str:
        parts = price_str.split(",")
        if len(parts[-1]) == 2:
            # Decimal comma: 1234,56 → 1234.56
            price_str = price_str.replace(",", ".")
        else:
            price_str = price_str.replace(",", "")
    # else: plain integer or dot-decimal (999.99) — keep as is

    try:
        return Decimal(price_str)
    except Exception:
        return None


def extract_csrf_token(response_text: str, pattern: str = r'"csrf_token":"([^"]+)"') -> str | None:
    """Extract CSRF token from response text using regex."""
    match = re.search(pattern, response_text)
    if match:
        return match.group(1)
    return None
