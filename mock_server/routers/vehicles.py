"""Vehicle lookup router with cascading endpoints.

Replicates the typical insurance form flow:
Year -> Brand -> Model -> Body Type -> Fuel Type -> Characteristics
"""

import json
from pathlib import Path
from fastapi import APIRouter, HTTPException

router = APIRouter()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "vehicles_db.json"

with open(DATA_PATH, "r", encoding="utf-8") as f:
    VEHICLES_DB = json.load(f)


@router.get("/vehicles/brands")
async def get_brands(build_year: int):
    """Get available vehicle brands for a specific build year."""
    year_data = VEHICLES_DB.get(str(build_year))
    if not year_data:
        raise HTTPException(status_code=404, detail=f"No data for year {build_year}")
    return [
        {"code": code, "name": info["name"]}
        for code, info in year_data.items()
    ]


@router.get("/vehicles/models")
async def get_models(build_year: int, brand: str):
    """Get available models for a brand and year."""
    year_data = VEHICLES_DB.get(str(build_year))
    if not year_data:
        raise HTTPException(status_code=404, detail=f"No data for year {build_year}")
    brand_data = year_data.get(brand)
    if not brand_data:
        raise HTTPException(status_code=404, detail=f"Brand {brand} not found")
    return [
        {"code": code, "name": info["name"]}
        for code, info in brand_data["models"].items()
    ]


@router.get("/vehicles/body-types")
async def get_body_types(build_year: int, brand: str, model: str):
    """Get body types for a specific model."""
    try:
        model_data = VEHICLES_DB[str(build_year)][brand]["models"][model]
    except KeyError:
        raise HTTPException(status_code=404, detail="Model not found")
    return [
        {"code": code, "name": name}
        for code, name in model_data["body_types"].items()
    ]


@router.get("/vehicles/fuel-types")
async def get_fuel_types(build_year: int, brand: str, model: str, body_type: str):
    """Get fuel types for a specific body type."""
    try:
        body_data = VEHICLES_DB[str(build_year)][brand]["models"][model]["body_types"]
    except KeyError:
        raise HTTPException(status_code=404, detail="Configuration not found")
    if body_type not in body_data:
        raise HTTPException(status_code=404, detail=f"Body type {body_type} not found")
    fuels = VEHICLES_DB[str(build_year)][brand]["models"][model].get("fuel_types", {})
    return [
        {"code": code, "name": name}
        for code, name in fuels.items()
    ]


@router.get("/vehicles/characteristics")
async def get_characteristics(build_year: int, brand: str, model: str, body_type: str, fuel_type: str):
    """Get complete vehicle characteristics for quoting."""
    try:
        char = VEHICLES_DB[str(build_year)][brand]["models"][model]["characteristics"]
    except KeyError:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return {
        "vehicle_type_version": char["vehicle_type_version"],
        "code_sra": char["code_sra"],
        "power_hp": char["power_hp"],
        "displacement": char["displacement"],
        "fuel_type": fuel_type,
        "body_type": body_type,
    }
