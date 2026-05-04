"""Quote submission and retrieval router."""

import time
import uuid
import random
from fastapi import APIRouter, HTTPException, Request

router = APIRouter()

QUOTES_DB = {}


@router.post("/quotes/submit")
async def submit_quote(request: Request):
    """Submit quote data and receive a quote ID for polling."""
    body = await request.json()

    quote_id = str(uuid.uuid4())
    QUOTES_DB[quote_id] = {
        "status": "calculating",
        "submitted_at": time.time(),
        "profile": body,
    }

    return {
        "status": "OK",
        "quote_id": quote_id,
        "message": "Quote calculation started. Poll /quotes/results to retrieve.",
    }


@router.get("/quotes/results/{quote_id}")
async def get_quote_results(quote_id: str):
    """Retrieve calculated quote results."""
    quote = QUOTES_DB.get(quote_id)
    if not quote:
        raise HTTPException(status_code=404, detail="Quote ID not found")

    elapsed = time.time() - quote["submitted_at"]
    if elapsed < 2:
        return {
            "status": "calculating",
            "quote_id": quote_id,
            "message": "Quote is still being calculated. Please retry.",
        }

    profile = quote["profile"]
    base_premium = random.randint(400, 1200)

    vehicle_year = profile.get("vehicle_year", 2020)
    year_factor = (vehicle_year - 2010) * 15

    birth_year = int(profile.get("birth_date", "1985-01-01").split("-")[0])
    age = 2025 - birth_year
    age_factor = max(0, (30 - age) * 20)

    final_premium = base_premium + year_factor + age_factor

    return {
        "status": "completed",
        "quote_id": quote_id,
        "offers": [
            {
                "name": "Base Coverage",
                "annual_premium": round(final_premium, 2),
                "monthly_premium": round(final_premium / 12, 2),
                "coverages": ["Third Party Liability", "Legal Protection"],
            },
            {
                "name": "Full Coverage",
                "annual_premium": round(final_premium * 1.45, 2),
                "monthly_premium": round(final_premium * 1.45 / 12, 2),
                "coverages": [
                    "Third Party Liability",
                    "Legal Protection",
                    "Collision",
                    "Theft",
                    "Fire",
                ],
                "recommended": True,
            },
            {
                "name": "Premium Coverage",
                "annual_premium": round(final_premium * 1.85, 2),
                "monthly_premium": round(final_premium * 1.85 / 12, 2),
                "coverages": [
                    "Third Party Liability",
                    "Legal Protection",
                    "Collision",
                    "Theft",
                    "Fire",
                    "Roadside Assistance",
                    "Windshield",
                    "Vandalism",
                ],
            },
        ],
    }
