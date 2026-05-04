"""Dispatcher principale — orchestra i scraper per country.

- @retry Tenacity su ScraperException (wait=3s, max_attempts=2)
- scrape_profile(): singolo entry point per website+coverage
- scrape_de_profile() / scrape_fr_profile(): aggregano tutti i siti del paese

Usage:
    python scrapers/main.py
"""

import json
import sys
import uuid
from datetime import datetime
from pathlib import Path

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scrapers.browser_scrapers import de_huk
from scrapers.hybrid_scraper import main as hybrid_scraper
from scrapers.request_scrapers import de_allianz, de_sparkasse, fr_allianz, fr_groupama
from src.utils.exceptions import NotSupportedException, ScraperException
from src.utils.logger import Logger


@retry(
    wait=wait_fixed(3),
    stop=stop_after_attempt(2),
    retry=retry_if_exception_type(ScraperException),
    reraise=True,
)
def scrape_profile(
    profile: dict,
    country: str,
    website: str,
    coverage: int,
    correlation_id: str,
) -> tuple[dict, object]:
    """Esegue un singolo scraper con retry automatico su ScraperException.

    Args:
        profile: Dati del veicolo e del conducente
        country: Codice paese ("de", "fr", ...)
        website: Nome sito ("de_allianz", "fr_groupama", ...)
        coverage: Livello copertura (0=base, 5=extended, 8=full, ...)
        correlation_id: UUID per tracciabilità nei log

    Returns:
        (premiums_dict, payload) — stesso formato dei singoli scraper

    Raises:
        ScraperException: Dopo max_attempts tentativi falliti.
        NotSupportedException: Se website non è implementato.
    """
    logger = Logger(correlation_id=correlation_id, country=country, caller_id=website)
    logger.info(f"Scraping {website} (coverage={coverage})...")

    if website == "de_allianz":
        return de_allianz.get_premium(
            hsn=profile["hsn"],
            tsn=profile["tsn"],
            bonus_malus=profile["BonusMalusMTPL"],
            zipcode=profile["dsc_zip_code"],
            birthdate=profile.get("BirthdayDate", "1985-06-15"),
            license_date=profile.get("LicenseDate", "2003-06-15"),
            annual_mileage=profile.get("AnnualMileage", "12000"),
        )

    elif website == "de_sparkasse":
        return de_sparkasse.get_premium(
            hsn=profile["hsn"],
            tsn=profile["tsn"],
            zipcode=profile["dsc_zip_code"],
            bonus_malus=profile["BonusMalusMTPL"],
            birthdate=profile.get("BirthdayDate", "1985-06-15"),
            annual_mileage=profile.get("AnnualMileage", "12000"),
        )

    elif website == "de_huk":
        # Converte date YYYY-MM-DD → DD.MM.YYYY per il form HTML
        def _fmt(d: str) -> str:
            return datetime.strptime(d, "%Y-%m-%d").strftime("%d.%m.%Y")

        browser_profile = {
            "car_brand_code": profile["hsn"],
            "car_model_code": profile["tsn"],
            "zipcode": profile["dsc_zip_code"],
            "bonus_malus": profile["BonusMalusMTPL"],
            "annual_mileage": int(profile.get("AnnualMileage", "12000")),
            "birthdate": _fmt(profile.get("BirthdayDate", "1985-06-15")),
            "license_date": _fmt(profile.get("RegistrationDate", "2018-01-15")),
            "coverage": profile.get("dsc_coverage", "base"),
            "correlation_id": correlation_id,
        }
        return de_huk.extract_premium(browser_profile)

    elif website == "fr_allianz":
        # fr_allianz usa "zipcode"; il profilo FR ha "dsc_zip_code" → normalizzo
        fr_profile = dict(profile)
        if "zipcode" not in fr_profile and "dsc_zip_code" in fr_profile:
            fr_profile["zipcode"] = fr_profile["dsc_zip_code"]
        return fr_allianz.get_premium(
            profile=fr_profile,
            correlation_id=correlation_id,
        )

    elif website == "fr_groupama":
        return fr_groupama.get_premium(
            num_customer_age=profile["num_customer_age"],
            bonus_malus=profile["bonus_malus"],
            groupama_vehicle_id=profile["groupama_vehicle_id"],
            car_registration_year=profile["dt_vehicle_year_only"],
            zipcode=profile["dsc_zip_code"],
            coverage=coverage,
        )

    elif website == "hybrid_provider":
        result = hybrid_scraper.get_premium(profile=profile, correlation_id=correlation_id)
        if result is None:
            raise ScraperException("Hybrid scraper failed", exception_type="HYBRID ERROR")
        return result

    else:
        raise NotSupportedException(f"Website '{website}' not implemented")


def scrape_de_profile(profile: dict, correlation_id: str) -> dict:
    """Lancia tutti gli scraper DE per un profilo e aggrega i risultati.

    Ogni sito viene eseguito indipendentemente — il fallimento di uno
    non blocca gli altri.

    Args:
        profile: Profilo con hsn, tsn, dsc_zip_code, BonusMalusMTPL, ...
        correlation_id: UUID per log correlati

    Returns:
        Dict aggregato: {"de_allianz": {0: 456.78, 5: 389.12, ...},
                         "de_sparkasse": {0: 345.00, 5: 521.00}, ...}
    """
    logger = Logger(correlation_id=correlation_id, country="de", caller_id="dispatcher")
    results = {}

    for website in ["de_allianz", "de_sparkasse", "de_huk"]:
        try:
            premiums, _ = scrape_profile(profile, "de", website, coverage=0, correlation_id=correlation_id)
            results.update(premiums)
            logger.info(f"{website}: {premiums}")
        except NotSupportedException as e:
            logger.warning(f"{website} not implemented: {e}")
        except ScraperException as e:
            logger.error(f"{website} failed: {e.exception_type} — {e}")

    return results


def scrape_fr_profile(profile: dict, correlation_id: str) -> dict:
    """Lancia tutti gli scraper FR per un profilo e aggrega i risultati.

    Args:
        profile: Profilo con car_year, car_brand, car_model, car_bodytype,
                 car_fueltype, zipcode, num_customer_age, bonus_malus,
                 groupama_vehicle_id, dt_vehicle_year_only, dsc_zip_code
        correlation_id: UUID per log correlati

    Returns:
        Dict aggregato: {"fr_allianz": {0: 567.89}, "fr_groupama": {0: 510.00, 8: 682.00}}
    """
    logger = Logger(correlation_id=correlation_id, country="fr", caller_id="dispatcher")
    results = {}

    for website, coverage in [("fr_allianz", 0), ("fr_groupama", 0), ("fr_groupama", 8)]:
        key = f"{website}_{coverage}" if website == "fr_groupama" else website
        try:
            premiums, _ = scrape_profile(profile, "fr", website, coverage=coverage, correlation_id=correlation_id)
            # Merge invece di sovrascrivere (fr_groupama può avere coverage 0 e 8)
            for site_name, site_premiums in premiums.items():
                if site_name in results:
                    results[site_name].update(site_premiums)
                else:
                    results[site_name] = site_premiums
            logger.info(f"{key}: {premiums}")
        except NotSupportedException as e:
            logger.warning(f"{website} not implemented: {e}")
        except ScraperException as e:
            logger.error(f"{key} failed: {e.exception_type} — {e}")

    return results


def main():
    """Esegue il dispatcher su tutti i profili DE e FR."""
    base = Path(__file__).parent

    de_profiles_path = base / "request_scrapers" / "profiles_de.json"
    fr_profiles_path = base / "request_scrapers" / "profiles_fr.json"

    print("=" * 70)
    print("QUOTESCOUT DISPATCHER — STARTED")
    print("=" * 70)

    # ─── Profili DE ───────────────────────────────────────────────────────────
    if de_profiles_path.exists():
        with open(de_profiles_path, encoding="utf-8") as f:
            de_profiles = json.load(f)

        print(f"\n[DE] Processing {len(de_profiles)} profiles...")
        for profile in de_profiles:
            cid = str(uuid.uuid4())[:8]
            print(f"\n[{cid}] Profile: {profile['id_profile']}")
            results = scrape_de_profile(profile, cid)
            for site, premiums in results.items():
                formatted = {k: f"€{v:.2f}" for k, v in premiums.items()}
                print(f"  {site}: {formatted}")

    # ─── Profili FR ───────────────────────────────────────────────────────────
    if fr_profiles_path.exists():
        with open(fr_profiles_path, encoding="utf-8") as f:
            fr_profiles = json.load(f)

        print(f"\n[FR] Processing {len(fr_profiles)} profiles...")
        for profile in fr_profiles:
            cid = str(uuid.uuid4())[:8]
            print(f"\n[{cid}] Profile: {profile['id_profile']}")
            results = scrape_fr_profile(profile, cid)
            for site, premiums in results.items():
                formatted = {k: f"€{v:.2f}" for k, v in premiums.items()}
                print(f"  {site}: {formatted}")

    print("\n" + "=" * 70)
    print("DISPATCHER — COMPLETED")
    print("=" * 70)


if __name__ == "__main__":
    main()
