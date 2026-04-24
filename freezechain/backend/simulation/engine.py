import asyncio
import json
import os
import uuid
from collections import defaultdict

from tigergraph import queries as tg
from simulation.ws_manager import manager

MOCK = os.getenv("MOCK_MODE", "false").lower() == "true"

BANKS = [
    {"bank_id": "AXIS-001", "name": "Axis Bank", "trust_score": 0.88},
    {"bank_id": "HDFC-001", "name": "HDFC Bank", "trust_score": 0.92},
    {"bank_id": "ICICI-001", "name": "ICICI Bank", "trust_score": 0.85},
]

SCENARIOS = {
    "mule_chain": {
        "accounts": [
            "A-001",
            "A-002",
            "A-003",
            "A-004",
            "A-005",
            "A-006",
            "A-007",
            "A-008",
            "A-009",
            "A-010",
            "M-001",
            "M-002",
            "M-003",
            "M-004",
            "M-005",
            "B-001",
            "B-002",
            "B-003",
            "B-004",
            "B-005",
        ],
        "transfers": [
            ("A-001", "A-002", 50000),
            ("A-002", "A-003", 48000),
            ("A-003", "A-004", 46000),
            ("A-004", "M-001", 44000),
            ("M-001", "M-002", 42000),
            ("M-002", "B-001", 40000),
            ("A-001", "A-005", 15000),
            ("A-005", "M-003", 14000),
            ("A-003", "A-006", 12000),
            ("A-006", "M-004", 11000),
            ("A-007", "A-008", 20000),
            ("A-008", "A-009", 19000),
            ("A-009", "M-005", 18000),
            ("M-005", "B-002", 17000),
            ("A-010", "A-004", 8000),
            ("B-003", "B-004", 5000),
            ("B-004", "B-005", 4500),
        ],
        "signals": [
            ("AXIS-001", "A-001", 0.91, 1, "Rapid outbound volume detected"),
            ("HDFC-001", "A-001", 0.85, 1, "Same account — velocity pattern"),
            ("ICICI-001", "A-003", 0.78, 2, "Intermediate relay account"),
            ("AXIS-001", "A-004", 0.88, 2, "Aggregation point flagged"),
            ("HDFC-001", "A-004", 0.82, 2, "Same cluster — independent flag"),
            ("ICICI-001", "M-001", 0.93, 3, "Terminal mule account confirmed"),
            ("AXIS-001", "M-002", 0.90, 3, "Secondary mule — exit point"),
            ("HDFC-001", "M-001", 0.87, 3, "Mule confirmed by second institution"),
        ],
    },
    "ring_network": {
        "accounts": [
            "R-001",
            "R-002",
            "R-003",
            "R-004",
            "R-005",
            "R-006",
            "R-007",
            "R-008",
            "R-009",
            "R-010",
            "R-011",
            "R-012",
            "X-001",
            "X-002",
            "X-003",
            "X-004",
            "X-005",
            "X-006",
            "X-007",
            "X-008",
        ],
        "transfers": [
            ("R-001", "R-002", 30000),
            ("R-002", "R-003", 29000),
            ("R-003", "R-004", 28000),
            ("R-004", "R-005", 27000),
            ("R-005", "R-006", 26000),
            ("R-006", "R-001", 25000),
            ("R-007", "R-008", 20000),
            ("R-008", "R-009", 19000),
            ("R-009", "R-010", 18000),
            ("R-010", "R-007", 17000),
            ("R-001", "R-007", 10000),
            ("R-004", "R-010", 9000),
            ("X-001", "R-001", 5000),
            ("R-006", "X-002", 5000),
            ("X-003", "R-007", 4000),
            ("R-010", "X-004", 4000),
            ("X-005", "X-006", 3000),
            ("X-006", "X-007", 3000),
            ("X-007", "X-008", 2500),
        ],
        "signals": [
            ("AXIS-001", "R-001", 0.80, 1, "Ring entry flagged"),
            ("HDFC-001", "R-001", 0.76, 1, "Same node — circular pattern"),
            ("ICICI-001", "R-004", 0.72, 2, "Mid-ring relay"),
            ("AXIS-001", "R-007", 0.78, 2, "Secondary ring detected"),
            ("HDFC-001", "R-007", 0.74, 2, "Ring confirmed independently"),
            ("ICICI-001", "R-001", 0.81, 1, "Third institution flags entry"),
        ],
    },
    "rapid_burst": {
        "accounts": [
            "S-001",
            "S-002",
            "S-003",
            "S-004",
            "S-005",
            "S-006",
            "S-007",
            "S-008",
            "S-009",
            "S-010",
            "T-001",
            "T-002",
            "T-003",
            "T-004",
            "T-005",
            "U-001",
            "U-002",
            "U-003",
            "U-004",
            "U-005",
        ],
        "transfers": [
            ("S-001", "S-002", 10000),
            ("S-001", "S-003", 10500),
            ("S-001", "S-004", 9800),
            ("S-001", "S-005", 11200),
            ("S-001", "S-006", 9500),
            ("S-001", "S-007", 10800),
            ("S-002", "T-001", 9000),
            ("S-003", "T-002", 9500),
            ("S-004", "T-003", 8800),
            ("S-005", "T-004", 10000),
            ("S-006", "T-005", 8500),
            ("T-001", "U-001", 8000),
            ("T-002", "U-001", 8500),
            ("T-003", "U-002", 8200),
            ("T-004", "U-002", 9000),
            ("T-005", "U-003", 7800),
            ("U-001", "U-004", 15000),
            ("U-002", "U-004", 16000),
            ("U-004", "U-005", 28000),
        ],
        "signals": [
            ("AXIS-001", "S-001", 0.94, 1, "15+ transfers in 90 minutes"),
            ("HDFC-001", "S-001", 0.89, 1, "Burst confirmed independently"),
            ("ICICI-001", "T-001", 0.76, 2, "Burst recipient flagged"),
            ("AXIS-001", "U-001", 0.85, 3, "Convergence account detected"),
            ("HDFC-001", "U-001", 0.81, 3, "Same convergence — two banks agree"),
            ("ICICI-001", "U-004", 0.88, 3, "Exit aggregation point"),
            ("AXIS-001", "U-005", 0.91, 3, "Terminal exit — high confidence"),
        ],
    },
}


def _mock_overlap_from_prefix(prefix):
    banks_per_acct = defaultdict(set)
    for bank_id, acc_id, *_ in prefix:
        banks_per_acct[acc_id].add(bank_id)
    overlap_accounts = [a for a, bs in banks_per_acct.items() if len(bs) >= 2]
    return len(overlap_accounts) > 0, len(overlap_accounts)


async def run_scenario(scenario_name: str):
    s = SCENARIOS.get(scenario_name)
    if not s:
        return {"error": f"Unknown scenario: {scenario_name}"}

    if not MOCK:
        for b in BANKS:
            tg.seed_bank(b["bank_id"], b["name"], b["trust_score"])
        for i, acc_id in enumerate(s["accounts"]):
            bank = BANKS[i % len(BANKS)]
            tg.seed_account(acc_id, bank["bank_id"])
        for src, dst, amt in s["transfers"]:
            tg.seed_transfer(src, dst, amt, f"TXN-{uuid.uuid4().hex[:8]}")

    results = []
    primary_account = s["accounts"][0]
    mock_score = 0.0
    mock_banks = set()

    for idx, (bank_id, acc_id, conf, hop, evidence) in enumerate(s["signals"]):
        await asyncio.sleep(1.5)
        sig_id = f"SIG-{uuid.uuid4().hex[:8].upper()}"

        if not MOCK:
            try:
                tg.upsert_signal(sig_id, bank_id, acc_id, conf, hop, evidence)
                consensus = tg.run_consensus_engine(primary_account)
                overlap = tg.run_overlap_detection(primary_account)
                graph_data = tg.get_graph_subgraph(primary_account)
            except Exception as e:
                print(f"[SIM] TG error on step {idx}: {e}")
                continue
        else:
            mock_banks.add(bank_id)
            mock_score = min(97, mock_score + conf * 100 * 0.55)
            prefix = s["signals"][: idx + 1]
            overlap_triggered, overlap_count = _mock_overlap_from_prefix(prefix)
            consensus = {
                "consensus_score": round(mock_score, 1),
                "supporting_banks": sorted(mock_banks),
                "total_signals": idx + 1,
            }
            overlap = {
                "consensus_triggered": overlap_triggered,
                "overlap_count": overlap_count,
            }
            graph_data = {
                "nodes": [{"id": a, "type": "account"} for a in s["accounts"]],
                "edges": [
                    {"from": f, "to": t, "amount": a} for f, t, a in s["transfers"]
                ],
            }

        payload = {
            "type": "consensus_update",
            "signal_id": sig_id,
            "bank_id": bank_id,
            "account_id": acc_id,
            "confidence": conf,
            "evidence": evidence,
            "consensus_score": consensus["consensus_score"],
            "supporting_banks": consensus["supporting_banks"],
            "total_signals": consensus["total_signals"],
            "overlap_triggered": overlap["consensus_triggered"],
            "overlap_count": overlap.get("overlap_count", 0),
            "graph": graph_data,
        }
        await manager.broadcast(json.dumps(payload))
        results.append(payload)

    final_score = results[-1]["consensus_score"] if results else 0
    return {
        "scenario": scenario_name,
        "steps": len(results),
        "final_score": final_score,
    }
