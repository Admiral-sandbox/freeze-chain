import uuid
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from services.consensus_service import process_signal

router = APIRouter(prefix="/api/v1", tags=["signals"])

DEMO_BANK_NAME_TO_ID = {
    "Axis Bank": "bank_axis",
    "HDFC Bank": "bank_hdfc",
    "ICICI Bank": "bank_icici",
    "SBI": "bank_sbi",
    "Kotak": "bank_kotak",
}


def _normalize_bank_id(bank_id: str) -> str:
    bank_id = bank_id.strip()
    if bank_id in DEMO_BANK_NAME_TO_ID:
        return DEMO_BANK_NAME_TO_ID[bank_id]
    return bank_id

class SignalRequest(BaseModel):
    bank_id:    str   = Field(..., min_length=1)
    account_id: str   = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    hop_depth:  int   = Field(default=1, ge=1, le=5)
    evidence:   str   = Field(default="")

@router.post("/signal")
async def submit_signal(req: SignalRequest):
    signal_id = f"SIG-{uuid.uuid4().hex[:8].upper()}"
    bank_id = _normalize_bank_id(req.bank_id)
    try:
        result = await process_signal(
            signal_id, bank_id, req.account_id,
            req.confidence, req.hop_depth, req.evidence,
        )
        return {"status": "ok", "signal_id": signal_id, **result}
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Internal error: {type(e).__name__}"
        ) from e
