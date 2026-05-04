"""Utility di pulizia e normalizzazione valori numerici.

Gestisce formati numerici europei misti (1.234,56) e anglo-americani (1,234.56).
"""

import re


def clean_premium(value: str) -> float:
    """Converte una stringa con separatori misti in float.

    Determina automaticamente il separatore decimale in base alla posizione:
    l'ultimo separatore (. o ,) è trattato come decimale.

    Examples:
        "1.234,56" → 1234.56
        "1,234.56" → 1234.56
        "1234"     → 1234.0
        "999,99"   → 999.99
        "1.499"    → 1499.0
    """
    if not isinstance(value, str):
        value = str(value)

    cleaned = re.sub(r"[^\d.,]", "", value)
    if not cleaned:
        raise ValueError(f"No numeric content in: {value!r}")

    last_dot = cleaned.rfind(".")
    last_comma = cleaned.rfind(",")
    decimal_index = max(last_dot, last_comma)

    if decimal_index == -1:
        return float(cleaned)

    integer_part = re.sub(r"[.,]", "", cleaned[:decimal_index])
    fractional_part = re.sub(r"[.,]", "", cleaned[decimal_index + 1:])

    return float(f"{integer_part}.{fractional_part}")


def clean_digit_value(value: str, default: int = 0) -> int:
    """Estrae il primo intero da una stringa.

    Args:
        value: Stringa da cui estrarre il numero intero
        default: Valore di default se il parsing fallisce

    Examples:
        "3 anni"   → 3
        "SF 5"     → 5
        "no value" → 0
    """
    match = re.search(r"\d+", str(value))
    if match:
        return int(match.group())
    return default
