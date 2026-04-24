import os
from datetime import datetime, timezone
from .client import get_connection

MOCK = os.getenv("MOCK_MODE", "false").lower() == "true"

def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

# ── Mock data ──────────────────────────────────────────────────────────────
MOCK_GRAPH = {
    "nodes": [
        {"id": "A-001", "type": "account"}, {"id": "A-002", "type": "account"},
        {"id": "A-003", "type": "account"}, {"id": "A-004", "type": "account"},
        {"id": "M-001", "type": "account"}, {"id": "M-002", "type": "account"},
    ],
    "edges": [
        {"from": "A-001", "to": "A-002", "amount": 50000},
        {"from": "A-002", "to": "A-004", "amount": 48000},
        {"from": "A-003", "to": "A-004", "amount": 22000},
        {"from": "A-004", "to": "M-001", "amount": 45000},
        {"from": "A-004", "to": "M-002", "amount": 25000},
    ]
}

# ── Upserts ────────────────────────────────────────────────────────────────
def upsert_signal(signal_id, bank_id, account_id, confidence, hop_depth, evidence):
    if MOCK:
        return True
    conn = get_connection()
    conn.upsertVertex("Signal", signal_id, attributes={
        "confidence": confidence, "hop_depth": hop_depth,
        "evidence": evidence, "created_at": _now(),
    })
    conn.upsertEdge("Signal", signal_id, "TARGETS",      "Account", account_id)
    conn.upsertEdge("Signal", signal_id, "GENERATED_BY", "Bank",    bank_id)
    return True

def seed_bank(
    bank_id,
    name,
    trust_score,
    confidence_score=0.0,
    is_flagged=False,
    sfi_score=0.0,
    community_id=0,
    pagerank_score=0.0,
    total_assets=0.0,
):
    if MOCK:
        return
    conn = get_connection()
    conn.upsertVertex("Bank", bank_id, attributes={
        "name": name,
        "trust_score": trust_score,
        "confidence_score": confidence_score,
        "is_flagged": is_flagged,
        "sfi_score": sfi_score,
        "community_id": community_id,
        "pagerank_score": pagerank_score,
        "total_assets": total_assets,
    })

def seed_account(account_id, bank_id, base_risk=0.0):
    if MOCK:
        return
    conn = get_connection()
    conn.upsertVertex("Account", account_id, attributes={
        "bank_id": bank_id, "base_risk": base_risk, "created_at": _now()
    })

def seed_transfer(from_id, to_id, amount, txn_id):
    if MOCK:
        return
    conn = get_connection()
    ts = _now()
    conn.upsertVertex(
        "Transaction",
        txn_id,
        attributes={
            "amount": float(amount),
            "currency": "INR",
            "txn_type": "TRANSFER",
            "created_at": ts,
        },
    )
    conn.upsertEdge(
        "Account",
        from_id,
        "TRANSFER",
        "Account",
        to_id,
        attributes={"amount": amount, "timestamp": ts, "txn_id": txn_id},
    )
    conn.upsertEdge("Transaction", txn_id, "INVOLVES", "Account", from_id)
    conn.upsertEdge("Transaction", txn_id, "INVOLVES", "Account", to_id)


def seed_bank_transfer(from_bank_id, to_bank_id, amount, stress_level=0.0, txn_id=None):
    if MOCK:
        return
    conn = get_connection()
    ts = _now()
    bank_txn_id = txn_id or f"BANK-{from_bank_id}-{to_bank_id}"
    conn.upsertEdge(
        "Bank",
        from_bank_id,
        "BANK_TRANSFER",
        "Bank",
        to_bank_id,
        attributes={
            "amount": float(amount),
            "stress_level": float(stress_level),
            "timestamp": ts,
            "txn_id": bank_txn_id,
        },
    )

# ── Queries ────────────────────────────────────────────────────────────────
def run_network_discovery(account_id, max_hops=3):
    if MOCK:
        return {"connected_accounts": [n["id"] for n in MOCK_GRAPH["nodes"]], "transfer_edges": MOCK_GRAPH["edges"]}
    conn = get_connection()
    r = conn.runInstalledQuery("network_discovery", {"start_account": account_id, "max_hops": max_hops})
    return {"connected_accounts": r[0].get("connected_accounts", []), "transfer_edges": r[1].get("transfer_edges", [])}

def run_consensus_engine(account_id):
    if MOCK:
        return {"consensus_score": 0.0, "supporting_banks": [], "total_signals": 0}
    conn = get_connection()
    r = conn.runInstalledQuery("consensus_engine", {"target_account": account_id})
    return {
        "consensus_score": round(r[0].get("consensus_score", 0.0), 1),
        "supporting_banks": r[1].get("supporting_banks", []),
        "total_signals": r[2].get("total_signals", 0),
    }

def run_overlap_detection(account_id, hops=3):
    if MOCK:
        return {"overlap_accounts": [], "overlap_count": 0, "consensus_triggered": False}
    conn = get_connection()
    r = conn.runInstalledQuery("overlap_detection", {"root_account": account_id, "hops": hops})
    return {
        "overlap_accounts": r[0].get("overlap_accounts", []),
        "overlap_count": r[1].get("overlap_count", 0),
        "consensus_triggered": r[2].get("consensus_triggered", False),
    }

def _merge_tg_results(r):
    merged = {}
    if not r:
        return merged
    items = r if isinstance(r, list) else [r]
    for item in items:
        if isinstance(item, dict):
            merged.update(item)
    return merged


def run_evidence_path(source_id, target_id, max_hops=5):
    if MOCK:
        return {
            "path_accounts": [source_id, "A-004", target_id],
            "path_amounts": [48000.0, 44000.0],
            "path_timestamps": ["2025-01-01 10:00:00", "2025-01-01 10:04:00"],
            "hop_count": 2,
        }
    conn = get_connection()
    r = conn.runInstalledQuery(
        "evidence_path",
        {"source": source_id, "dest_acct": target_id, "max_hops": max_hops},
    )
    merged = _merge_tg_results(r)
    path = merged.get("path_accounts") or []
    amounts = merged.get("path_amounts") or []
    stamps = merged.get("path_timestamps") or []
    if not isinstance(path, list):
        path = [path] if path else []
    hop_count = max(0, len(path) - 1) if path else 0
    return {
        "path_accounts": path,
        "path_amounts": [float(x) for x in amounts] if amounts else [],
        "path_timestamps": [str(x) for x in stamps] if stamps else [],
        "hop_count": hop_count,
    }

def get_graph_subgraph(account_id, hops=2):
    if MOCK:
        return MOCK_GRAPH
    d = run_network_discovery(account_id, max_hops=hops)
    nodes = [{"id": a, "type": "account"} for a in d["connected_accounts"]]
    edges = [{"from": e.get("from_id"), "to": e.get("to_id"), "amount": e.get("amount", 0)} for e in d["transfer_edges"]]
    return {"nodes": nodes, "edges": edges}


def seed_all_banks():
    for bank in [
        ("Axis Bank", "Axis Bank", 0.88, 91.0, True, 0, 0.0, 8500.0),
        ("HDFC Bank", "HDFC Bank", 0.92, 67.0, True, 0, 0.0, 12000.0),
        ("ICICI Bank", "ICICI Bank", 0.85, 31.0, False, 0, 0.0, 9800.0),
        ("SBI", "SBI", 0.81, 12.0, False, 1, 0.0, 25000.0),
        ("Kotak", "Kotak", 0.79, 45.0, False, 1, 0.0, 6200.0),
    ]:
        bid, name, trust, confidence, flagged, community_id, pagerank, assets = bank
        seed_bank(
            bid,
            name,
            trust,
            confidence_score=confidence,
            is_flagged=flagged,
            community_id=community_id,
            pagerank_score=pagerank,
            total_assets=assets,
        )

    for from_bank, to_bank, amount, stress in [
        ("Axis Bank", "HDFC Bank", 850.0, 0.82),
        ("HDFC Bank", "ICICI Bank", 1200.0, 0.91),
        ("ICICI Bank", "SBI", 2100.0, 0.72),
        ("SBI", "Kotak", 450.0, 0.33),
        ("Kotak", "Axis Bank", 320.0, 0.28),
        ("HDFC Bank", "SBI", 680.0, 0.46),
        ("ICICI Bank", "Axis Bank", 290.0, 0.21),
    ]:
        seed_bank_transfer(from_bank, to_bank, amount, stress)
