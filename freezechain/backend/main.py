import asyncio
import json
import os
from contextlib import asynccontextmanager
from contextlib import suppress
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

from routes.consensus import router as consensus_router
from routes.signals import SignalRequest, router as signals_router, submit_signal
from routes.simulation import router as simulation_router
from routes.ws import router as ws_router
from services.data_ingestion import bootstrap_graph_if_empty, simulate_live_signals
from simulation.ws_manager import manager


# Bank name to vertex ID mapping (demo shape)
BANK_NAME_TO_ID = {
    "Axis Bank": "bank_axis",
    "HDFC Bank": "bank_hdfc",
    "ICICI Bank": "bank_icici",
    "SBI": "bank_sbi",
    "Kotak": "bank_kotak",
}

# Reverse mapping for display
BANK_ID_TO_NAME = {v: k for k, v in BANK_NAME_TO_ID.items()}


class CascadeRequest(BaseModel):
    bank_id: str
    shock_amount: float = 100.0

MOCK = os.getenv("MOCK_MODE", "false").lower() == "true"

DEMO_BANK_SFI = {
    "Axis Bank": 78.4,
    "HDFC Bank": 67.8,
    "ICICI Bank": 31.2,
    "SBI": 22.9,
    "Kotak": 18.6,
}

DEMO_BANK_DETAILS = {
    "Axis Bank": {"pagerank_score": 0.182, "community_id": 0, "flagged_neighbors": 3},
    "HDFC Bank": {"pagerank_score": 0.221, "community_id": 0, "flagged_neighbors": 4},
    "ICICI Bank": {"pagerank_score": 0.156, "community_id": 0, "flagged_neighbors": 2},
    "SBI": {"pagerank_score": 0.132, "community_id": 1, "flagged_neighbors": 1},
    "Kotak": {"pagerank_score": 0.101, "community_id": 1, "flagged_neighbors": 1},
}

DEMO_COMMUNITIES = {
    "Axis Bank": 0,
    "HDFC Bank": 0,
    "ICICI Bank": 0,
    "SBI": 1,
    "Kotak": 1,
}

DEMO_COMMUNITY_STRESS = {"0": 226.4, "1": 41.5}
INGESTION_SUMMARY = {}
BACKGROUND_TASKS = {"poll": None, "signals": None}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_connection():
    if MOCK:
        return None
    from tigergraph.client import get_connection

    return get_connection()


def _merge_tg_results(result):
    merged = {}
    if not result:
        return merged
    items = result if isinstance(result, list) else [result]
    for item in items:
        if isinstance(item, dict):
            merged.update(item)
    return merged


def compute_local_sfi_fallback():
    bank_sfi_scores = dict(DEMO_BANK_SFI)
    max_sfi = max(bank_sfi_scores.values()) if bank_sfi_scores else 0
    return {
        "bank_sfi_scores": bank_sfi_scores,
        "bank_details": DEMO_BANK_DETAILS,
        "network_state": "STABLE" if max_sfi < 30 else "STRESSED" if max_sfi < 60 else "CRITICAL",
        "max_sfi": max_sfi,
        "timestamp": _now_iso(),
    }


def _fallback_community_result():
    return {
        "communities": dict(DEMO_COMMUNITIES),
        "community_stress": dict(DEMO_COMMUNITY_STRESS),
    }


def _fallback_cascade_result(bank_id: str, shock_amount: float):
    ordered_banks = [bank_id, "HDFC Bank", "ICICI Bank", "SBI", "Kotak"]
    banks_affected = []
    current_loss = shock_amount
    cascade_path = []

    for depth, bank in enumerate(ordered_banks):
        is_defaulted = depth == 0 or current_loss > 60.0
        banks_affected.append(
            {
                "bank_id": bank,
                "projected_loss": round(current_loss, 1),
                "cascade_depth": depth,
                "is_defaulted": is_defaulted,
            }
        )
        if depth == 0:
            cascade_path.append(f"{bank}(SHOCKED:{round(shock_amount, 1)})")
        elif is_defaulted:
            cascade_path.append(f"{bank}(DEFAULTED)")
        else:
            cascade_path.append(f"{bank}(STRESSED:{round(current_loss, 1)})")
        current_loss = max(current_loss * 0.56, 2.5)

    return {
        "banks_affected": banks_affected,
        "total_network_loss": round(sum(b["projected_loss"] for b in banks_affected), 1),
        "cascade_path": cascade_path,
        "triggered_by": bank_id,
    }


async def _run_systemic_snapshot():
    conn = _get_connection()
    if conn is None:
        return compute_local_sfi_fallback(), _fallback_community_result()

    sfi_result = conn.runInstalledQuery("systemic_fragility_score", {"damping": 0.85, "max_iter": 10})
    sfi_data = sfi_result[0].get("systemic_fragility_scores", {}) if sfi_result else {}
    bank_details = {
        bank: {
            "sfi_score": score,
            "pagerank_score": DEMO_BANK_DETAILS.get(bank, {}).get("pagerank_score", 0.0),
            "community_id": DEMO_BANK_DETAILS.get(bank, {}).get("community_id", 0),
            "flagged_neighbors": DEMO_BANK_DETAILS.get(bank, {}).get("flagged_neighbors", 0),
        }
        for bank, score in sfi_data.items()
    }
    max_sfi = max(sfi_data.values()) if sfi_data else 0
    sfi_payload = {
        "bank_sfi_scores": sfi_data,
        "bank_details": bank_details,
        "network_state": "STABLE" if max_sfi < 30 else "STRESSED" if max_sfi < 60 else "CRITICAL",
        "max_sfi": max_sfi,
        "timestamp": _now_iso(),
    }

    community_result = conn.runInstalledQuery("run_community_detection", {"max_iter": 10, "max_pass": 3})
    community_merged = _merge_tg_results(community_result)
    communities = community_merged.get("communities") or dict(DEMO_COMMUNITIES)
    community_stress = community_merged.get("community_stress_totals") or dict(DEMO_COMMUNITY_STRESS)

    return sfi_payload, {"communities": communities, "community_stress": community_stress}


async def _broadcast_message(payload: dict):
    await manager.broadcast(json.dumps(payload))


async def _ensure_background_tasks():
    global BACKGROUND_TASKS
    if BACKGROUND_TASKS["poll"] is None or BACKGROUND_TASKS["poll"].done():
        BACKGROUND_TASKS["poll"] = asyncio.create_task(_poll_sfi_loop())
    if not MOCK and (BACKGROUND_TASKS["signals"] is None or BACKGROUND_TASKS["signals"].done()):
        BACKGROUND_TASKS["signals"] = asyncio.create_task(simulate_live_signals())


async def _poll_sfi_loop():
    while True:
        await asyncio.sleep(10)
        try:
            sfi_payload, _ = await _run_systemic_snapshot()
            await _broadcast_message({
                "type": "SFI_UPDATE",
                "scores": sfi_payload["bank_sfi_scores"],
                "network_state": sfi_payload["network_state"],
                "timestamp": sfi_payload["timestamp"],
            })

            if sfi_payload["max_sfi"] > 70:
                top_bank = max(sfi_payload["bank_sfi_scores"], key=sfi_payload["bank_sfi_scores"].get)
                await _broadcast_message({
                    "type": "NETWORK_ALERT",
                    "severity": "CRITICAL",
                    "message": f"{top_bank} SFI crossed 70 — systemic contagion risk elevated",
                    "affected_bank": top_bank,
                    "sfi_score": sfi_payload["bank_sfi_scores"][top_bank],
                    "recommended_action": "Trigger cascade simulation and notify RBI",
                })
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"SFI polling error: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global INGESTION_SUMMARY
    if not MOCK:
        try:
            INGESTION_SUMMARY = bootstrap_graph_if_empty()
            print(f"[startup] ingestion summary: {INGESTION_SUMMARY}")
            await _ensure_background_tasks()
        except Exception as e:
            print(f"[startup] TG ingestion skipped: {e}")
            print("[startup] Hint: set MOCK_MODE=true to run without TigerGraph")
    else:
        print("[startup] MOCK_MODE=true — TigerGraph not required")
    try:
        yield
    finally:
        for key, task in BACKGROUND_TASKS.items():
            if task is not None:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task


app = FastAPI(
    title="FreezeChain Consensus Engine",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(signals_router)
app.include_router(consensus_router)
app.include_router(simulation_router)
app.include_router(ws_router)


@app.get("/api/systemic-fragility")
async def get_systemic_fragility():
    try:
        sfi_payload, _ = await _run_systemic_snapshot()
        return sfi_payload
    except Exception:
        return compute_local_sfi_fallback()


@app.post("/api/cascade-simulation")
async def run_cascade_simulation(request: CascadeRequest):
    # Map bank display name to vertex ID
    vertex_id = BANK_NAME_TO_ID.get(request.bank_id)
    if not vertex_id:
        raise HTTPException(
            status_code=404,
            detail=f"Bank '{request.bank_id}' not found. Valid banks: {list(BANK_NAME_TO_ID.keys())}"
        )
    
    conn = _get_connection()
    if conn is None:
        payload = _fallback_cascade_result(request.bank_id, request.shock_amount)
    else:
        try:
            result = conn.runInstalledQuery(
                "cascade_simulation",
                {
                    "start_bank": vertex_id,  # Use vertex ID, not display name
                    "shock_amount": request.shock_amount,
                    "max_hops": 5,
                },
            )
            merged = _merge_tg_results(result)
            payload = {
                "banks_affected": merged.get("AllBanks", merged.get("banks_affected", [])),
                "total_network_loss": merged.get("total_network_loss", 0),
                "cascade_path": merged.get("cascade_sequence", merged.get("cascade_path", [])),
                "triggered_by": request.bank_id,
            }
        except Exception:
            payload = _fallback_cascade_result(request.bank_id, request.shock_amount)

    await _broadcast_message({"type": "CASCADE_SIMULATION", **payload})
    return {"type": "CASCADE_SIMULATION", **payload}


@app.post("/api/detect-communities")
async def detect_communities():
    conn = _get_connection()
    if conn is None:
        payload = _fallback_community_result()
    else:
        try:
            try:
                result = conn.runAlgorithm(
                    "tg_louvain",
                    params={"v_type": "Bank", "e_type": "BANK_TRANSFER", "max_iter": 10, "result_attr": "community_id"},
                )
            except Exception:
                result = conn.runInstalledQuery("run_community_detection", {"max_iter": 10, "max_pass": 3})

            merged = _merge_tg_results(result)
            payload = {
                "communities": merged.get("communities", dict(DEMO_COMMUNITIES)),
                "community_stress": merged.get("community_stress_totals", dict(DEMO_COMMUNITY_STRESS)),
            }
        except Exception:
            payload = _fallback_community_result()

    await _broadcast_message({"type": "COMMUNITIES_DETECTED", **payload})
    return {"type": "COMMUNITIES_DETECTED", **payload}


@app.get("/api/network-health")
async def get_network_health():
    try:
        sfi_payload, community_payload = await _run_systemic_snapshot()
        sfi_scores = sfi_payload["bank_sfi_scores"]
        community_stress = community_payload["community_stress"]
        top_banks = sorted(sfi_scores.items(), key=lambda item: item[1], reverse=True)[:3]
        top_bank = top_banks[0][0] if top_banks else None
        hottest_community = max(community_stress, key=community_stress.get) if community_stress else None
        max_sfi = max(sfi_scores.values()) if sfi_scores else 0
        return {
            "total_banks": len(sfi_scores),
            "flagged_banks": sum(1 for value in sfi_scores.values() if value > 40),
            "top_risk_bank": top_bank,
            "top_risk_sfi": sfi_scores.get(top_bank, 0) if top_bank else 0,
            "top_three_banks": [{"bank_id": bank, "sfi_score": score} for bank, score in top_banks],
            "hottest_community_id": hottest_community,
            "network_fragility_level": "CRITICAL" if max_sfi > 70 else "STRESSED" if max_sfi > 40 else "STABLE",
            "timestamp": _now_iso(),
        }
    except Exception:
        sfi_payload = compute_local_sfi_fallback()
        community_payload = _fallback_community_result()
        sfi_scores = sfi_payload["bank_sfi_scores"]
        community_stress = community_payload["community_stress"]
        top_banks = sorted(sfi_scores.items(), key=lambda item: item[1], reverse=True)[:3]
        top_bank = top_banks[0][0] if top_banks else None
        hottest_community = max(community_stress, key=community_stress.get) if community_stress else None
        return {
            "total_banks": len(sfi_scores),
            "flagged_banks": sum(1 for value in sfi_scores.values() if value > 40),
            "top_risk_bank": top_bank,
            "top_risk_sfi": sfi_scores.get(top_bank, 0) if top_bank else 0,
            "top_three_banks": [{"bank_id": bank, "sfi_score": score} for bank, score in top_banks],
            "hottest_community_id": hottest_community,
            "network_fragility_level": "CRITICAL" if max(sfi_scores.values(), default=0) > 70 else "STRESSED" if max(sfi_scores.values(), default=0) > 40 else "STABLE",
            "timestamp": _now_iso(),
        }


@app.post("/signal")
async def signal_alias(req: SignalRequest):
    """Alias for /api/v1/signal to support both endpoints"""
    return await submit_signal(req)


@app.get("/health")
def health():
    tg_status = "mock"
    if not MOCK:
        try:
            from tigergraph.client import get_connection

            conn = get_connection()
            conn.getVertexCount("*")
            tg_status = "connected"
        except Exception:
            tg_status = "unreachable"
    return {
        "status": "ok",
        "mock_mode": MOCK,
        "tigergraph": tg_status,
        "graph": os.getenv("TG_GRAPH", "FreezeChain"),
        "ingestion": INGESTION_SUMMARY,
    }
