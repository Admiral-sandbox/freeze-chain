from fastapi import APIRouter, HTTPException
from simulation.engine import run_scenario

router = APIRouter(prefix="/api/v1", tags=["simulation"])

VALID_SCENARIOS = {"mule_chain", "ring_network", "rapid_burst"}

@router.post("/simulate")
async def simulate(scenario: str = "mule_chain"):
    if scenario not in VALID_SCENARIOS:
        raise HTTPException(status_code=400, detail=f"scenario must be one of {VALID_SCENARIOS}")
    result = await run_scenario(scenario)
    return result
