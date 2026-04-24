import json
import os

from tigergraph import queries as tg
from simulation.ws_manager import manager

MOCK = os.getenv("MOCK_MODE", "false").lower() == "true"


async def process_signal(signal_id, bank_id, account_id, confidence, hop_depth, evidence):
    try:
        tg.upsert_signal(signal_id, bank_id, account_id, confidence, hop_depth, evidence)
    except Exception as e:
        print(f"[TG] upsert_signal failed: {e}")
        if not MOCK:
            raise RuntimeError(
                "TigerGraph unavailable. Set MOCK_MODE=true to run offline."
            ) from e

    try:
        consensus = tg.run_consensus_engine(account_id)
        overlap = tg.run_overlap_detection(account_id)
        graph_data = tg.get_graph_subgraph(account_id)
    except Exception as e:
        print(f"[TG] query failed: {e}")
        consensus = {"consensus_score": 0.0, "supporting_banks": [], "total_signals": 0}
        overlap = {
            "consensus_triggered": False,
            "overlap_count": 0,
            "overlap_accounts": [],
        }
        graph_data = {"nodes": [], "edges": []}

    payload = {
        "type": "consensus_update",
        "signal_id": signal_id,
        "bank_id": bank_id,
        "account_id": account_id,
        "consensus_score": consensus["consensus_score"],
        "supporting_banks": consensus["supporting_banks"],
        "total_signals": consensus["total_signals"],
        "overlap_triggered": overlap["consensus_triggered"],
        "overlap_count": overlap["overlap_count"],
        "graph": graph_data,
    }

    await manager.broadcast(json.dumps(payload))
    return payload
