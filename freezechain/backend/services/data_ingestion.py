import asyncio
import json
import os
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import httpx

from services.consensus_service import process_signal
from tigergraph.client import get_connection

DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "indian_banks.json"
DEFAULT_SIGNAL_INTERVAL = int(os.getenv("SIGNAL_INTERVAL_SECONDS", "4"))
RANDOM_SEED = int(os.getenv("INGESTION_RANDOM_SEED", "20260406"))

_rng = random.Random(RANDOM_SEED)

_RUNTIME: Dict[str, object] = {
    "bank_ids": [],
    "account_map": {},
    "assets": {},
    "dense_cluster": [],
    "edge_count": 0,
    "initialized": False,
    "primed": False,
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _safe_account_id(bank_id: str) -> str:
    normalized = "".join(ch for ch in bank_id.upper() if ch.isalnum())
    return f"ACCT-{normalized}"


def _normalize_bank_record(record: dict) -> dict:
    bank_id = str(record.get("bank_id") or record.get("name") or "").strip()
    if not bank_id:
        raise ValueError("bank record missing bank_id/name")

    name = str(record.get("name") or bank_id).strip()
    total_assets = float(record.get("total_assets") or _rng.uniform(1200.0, 50000.0))
    trust_score = float(record.get("trust_score") or _rng.uniform(0.70, 0.93))

    return {
        "bank_id": bank_id,
        "name": name,
        "total_assets": max(total_assets, 600.0),
        "trust_score": max(0.60, min(trust_score, 0.99)),
    }


def _load_bank_entities() -> List[dict]:
    source_url = os.getenv("BANK_DATA_URL", "").strip()

    if source_url:
        try:
            response = httpx.get(source_url, timeout=12)
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, dict):
                rows = payload.get("banks") or payload.get("data") or []
            else:
                rows = payload
            banks = [_normalize_bank_record(row) for row in rows]
            if banks:
                return banks
        except Exception as exc:
            print(f"[ingestion] BANK_DATA_URL fetch failed, falling back to file: {exc}")

    with DATASET_PATH.open("r", encoding="utf-8") as fh:
        rows = json.load(fh)
    banks = [_normalize_bank_record(row) for row in rows]
    if not banks:
        raise RuntimeError("No bank entities found in ingestion dataset")
    return banks


def _vertex_count(conn, vertex_type: str) -> int:
    raw = conn.getVertexCount(vertex_type)
    if isinstance(raw, int):
        return raw
    if isinstance(raw, dict):
        if vertex_type in raw and isinstance(raw[vertex_type], int):
            return raw[vertex_type]
        return int(sum(v for v in raw.values() if isinstance(v, int)))
    return 0


def _edge_count(conn, edge_type: str) -> int:
    try:
        raw = conn.getEdgeCount(edge_type)
    except Exception:
        return 0
    if isinstance(raw, int):
        return raw
    if isinstance(raw, dict):
        if edge_type in raw and isinstance(raw[edge_type], int):
            return raw[edge_type]
        return int(sum(v for v in raw.values() if isinstance(v, int)))
    return 0


def initialize_graph_data() -> dict:
    conn = get_connection()
    banks = _load_bank_entities()

    account_map: Dict[str, str] = {}
    asset_map: Dict[str, float] = {}

    for row in banks:
        bank_id = row["bank_id"]
        assets = row["total_assets"]
        baseline_confidence = round(_rng.uniform(6.0, 22.0), 2)

        conn.upsertVertex(
            "Bank",
            bank_id,
            attributes={
                "name": row["name"],
                "trust_score": row["trust_score"],
                "confidence_score": baseline_confidence,
                "is_flagged": False,
                "sfi_score": 0.0,
                "community_id": 0,
                "pagerank_score": 0.0,
                "total_assets": assets,
            },
        )

        account_id = _safe_account_id(bank_id)
        conn.upsertVertex(
            "Account",
            account_id,
            attributes={
                "bank_id": bank_id,
                "base_risk": round(_rng.uniform(0.02, 0.20), 4),
                "created_at": _now(),
            },
        )

        account_map[bank_id] = account_id
        asset_map[bank_id] = assets

    ranked = sorted(asset_map.items(), key=lambda item: item[1], reverse=True)
    dense_cluster = [bank_id for bank_id, _ in ranked[:4]]

    _RUNTIME["bank_ids"] = [row["bank_id"] for row in banks]
    _RUNTIME["account_map"] = account_map
    _RUNTIME["assets"] = asset_map
    _RUNTIME["dense_cluster"] = dense_cluster

    return {
        "banks_created": len(banks),
        "accounts_created": len(account_map),
        "dense_cluster": dense_cluster,
    }


def _weighted_choice(candidates: List[str], weights: List[float], k: int) -> List[str]:
    picked: List[str] = []
    pool = candidates[:]
    w = weights[:]
    while pool and len(picked) < k:
        total = sum(w)
        if total <= 0:
            break
        r = _rng.uniform(0, total)
        upto = 0.0
        idx = 0
        for i, wi in enumerate(w):
            upto += wi
            if upto >= r:
                idx = i
                break
        picked.append(pool.pop(idx))
        w.pop(idx)
    return picked


def _hydrate_runtime_from_existing_graph(conn) -> None:
    try:
        bank_vertices = conn.getVertices("Bank") or []
        account_vertices = conn.getVertices("Account") or []
    except Exception:
        bank_vertices = []
        account_vertices = []

    bank_ids: List[str] = []
    account_map: Dict[str, str] = {}
    asset_map: Dict[str, float] = {}

    for row in bank_vertices:
        bank_id = row.get("v_id") or row.get("bank_id")
        attrs = row.get("attributes", {})
        if not bank_id:
            continue
        bank_ids.append(bank_id)
        account_map.setdefault(bank_id, _safe_account_id(bank_id))
        try:
            asset_map[bank_id] = float(attrs.get("total_assets") or 0.0)
        except Exception:
            asset_map[bank_id] = 0.0

    for row in account_vertices:
        attrs = row.get("attributes", {})
        bank_id = attrs.get("bank_id")
        account_id = row.get("v_id")
        if bank_id and account_id:
            account_map[str(bank_id)] = str(account_id)

    dense_cluster = sorted(bank_ids, key=lambda bid: asset_map.get(bid, 0.0), reverse=True)[:4]
    _RUNTIME["bank_ids"] = bank_ids
    _RUNTIME["account_map"] = account_map
    _RUNTIME["assets"] = asset_map
    _RUNTIME["dense_cluster"] = dense_cluster
    _RUNTIME["initialized"] = True


def generate_interbank_network() -> dict:
    conn = get_connection()

    bank_ids: List[str] = list(_RUNTIME.get("bank_ids", []))
    account_map: Dict[str, str] = dict(_RUNTIME.get("account_map", {}))
    asset_map: Dict[str, float] = dict(_RUNTIME.get("assets", {}))
    dense_cluster: List[str] = list(_RUNTIME.get("dense_cluster", []))

    if not bank_ids:
        raise RuntimeError("initialize_graph_data must be called before generate_interbank_network")

    degree: Dict[str, int] = {bid: 0 for bid in bank_ids}
    unique_edges = set()
    created_edges = 0

    def upsert_link(src: str, dst: str, amount: float, stress_level: float):
        nonlocal created_edges
        edge_key = (src, dst)
        if edge_key in unique_edges:
            return
        unique_edges.add(edge_key)

        txn_id = f"IB-{uuid.uuid4().hex[:10].upper()}"
        ts = _now()

        conn.upsertEdge(
            "Bank",
            src,
            "BANK_TRANSFER",
            "Bank",
            dst,
            attributes={
                "amount": amount,
                "stress_level": stress_level,
                "timestamp": ts,
                "txn_id": txn_id,
            },
        )

        src_account = account_map[src]
        dst_account = account_map[dst]
        conn.upsertVertex(
            "Transaction",
            txn_id,
            attributes={
                "amount": amount,
                "currency": "INR",
                "txn_type": "INTERBANK",
                "created_at": ts,
            },
        )
        conn.upsertEdge(
            "Account",
            src_account,
            "TRANSFER",
            "Account",
            dst_account,
            attributes={"amount": amount, "timestamp": ts, "txn_id": txn_id},
        )
        conn.upsertEdge("Transaction", txn_id, "INVOLVES", "Account", src_account)
        conn.upsertEdge("Transaction", txn_id, "INVOLVES", "Account", dst_account)

        degree[src] += 1
        degree[dst] += 1
        created_edges += 1

    # Guarantee one dense, strongly connected community for demos.
    for i, src in enumerate(dense_cluster):
        for dst in dense_cluster[i + 1 :]:
            base = min(asset_map[src], asset_map[dst])
            amount = round(base * _rng.uniform(0.015, 0.045), 2)
            stress = round(_rng.uniform(0.45, 0.82), 3)
            upsert_link(src, dst, amount, stress)
            upsert_link(dst, src, amount * _rng.uniform(0.8, 1.15), stress)

    # Preferential attachment: larger & more connected banks attract more links.
    for src in bank_ids:
        if src in dense_cluster:
            continue

        candidates = [bid for bid in bank_ids if bid != src]
        weights = []
        for dst in candidates:
            hub_score = (degree[dst] + 1) ** 1.2
            asset_score = max(asset_map[dst], 500.0) ** 0.35
            weights.append(hub_score * asset_score)

        target_count = _rng.randint(2, 4)
        targets = _weighted_choice(candidates, weights, target_count)

        for dst in targets:
            base = min(asset_map[src], asset_map[dst])
            amount = round(base * _rng.uniform(0.008, 0.032), 2)
            stress = round(_rng.uniform(0.18, 0.78), 3)
            upsert_link(src, dst, amount, stress)

            # Bidirectional settlement edges are common in interbank exposure networks.
            if _rng.random() < 0.78:
                reverse_amount = round(amount * _rng.uniform(0.62, 1.28), 2)
                reverse_stress = round(min(0.95, stress + _rng.uniform(-0.12, 0.15)), 3)
                upsert_link(dst, src, reverse_amount, reverse_stress)

    _RUNTIME["edge_count"] = created_edges

    return {
        "edges_created": created_edges,
        "dense_cluster": dense_cluster,
    }


def _update_bank_confidence(conn, bank_id: str, new_confidence: float):
    flagged = new_confidence >= 55.0
    conn.upsertVertex(
        "Bank",
        bank_id,
        attributes={
            "confidence_score": round(new_confidence, 2),
            "is_flagged": flagged,
        },
    )


async def simulate_live_signals(interval_seconds: int = DEFAULT_SIGNAL_INTERVAL):
    conn = get_connection()
    bank_ids: List[str] = list(_RUNTIME.get("bank_ids", []))
    account_map: Dict[str, str] = dict(_RUNTIME.get("account_map", {}))
    dense_cluster: List[str] = list(_RUNTIME.get("dense_cluster", []))

    if not bank_ids or not account_map:
        print("[ingestion] live signal loop skipped: runtime graph context missing")
        return

    primed = bool(_RUNTIME.get("primed", False))
    confidence_cache = {bid: float(_rng.uniform(10.0, 28.0)) for bid in bank_ids}

    while True:
        try:
            if not primed:
                hotspot_account = account_map[dense_cluster[0]]
                focus_banks = dense_cluster[:3]
                forced_scores = [78.0, 66.0, 58.0]

                for idx, bank_id in enumerate(focus_banks):
                    confidence_cache[bank_id] = forced_scores[idx]
                    _update_bank_confidence(conn, bank_id, forced_scores[idx])
                    await process_signal(
                        signal_id=f"SIG-{uuid.uuid4().hex[:10].upper()}",
                        bank_id=bank_id,
                        account_id=hotspot_account,
                        confidence=min(0.99, forced_scores[idx] / 100.0),
                        hop_depth=1,
                        evidence="Dynamic overlap spike on shared exposure account",
                    )

                primed = True
                _RUNTIME["primed"] = True
            else:
                count = _rng.randint(1, 3)
                senders = _rng.sample(bank_ids, k=min(count, len(bank_ids)))
                for bank_id in senders:
                    if _rng.random() < 0.42 and dense_cluster:
                        target_account = account_map[_rng.choice(dense_cluster)]
                    else:
                        target_account = account_map[bank_id]

                    delta = _rng.uniform(-6.0, 14.0)
                    updated_conf = max(4.0, min(96.0, confidence_cache.get(bank_id, 18.0) + delta))
                    confidence_cache[bank_id] = updated_conf
                    _update_bank_confidence(conn, bank_id, updated_conf)

                    await process_signal(
                        signal_id=f"SIG-{uuid.uuid4().hex[:10].upper()}",
                        bank_id=bank_id,
                        account_id=target_account,
                        confidence=min(0.99, max(0.05, updated_conf / 100.0)),
                        hop_depth=_rng.randint(1, 3),
                        evidence="Streaming ingestion signal generated from dynamic risk model",
                    )

            await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[ingestion] signal loop error: {exc}")
            await asyncio.sleep(max(interval_seconds, 2))


def validate_ingestion() -> dict:
    conn = get_connection()

    bank_count = _vertex_count(conn, "Bank")
    account_count = _vertex_count(conn, "Account")
    bank_edge_count = _edge_count(conn, "BANK_TRANSFER")

    systemic_non_zero = False
    cascade_multi = False
    sample_max_sfi = 0.0

    top_bank = None
    assets = dict(_RUNTIME.get("assets", {}))
    if assets:
        top_bank = max(assets, key=assets.get)

    try:
        sfi_result = conn.runInstalledQuery("systemic_fragility_score", {"damping": 0.85, "max_iter": 5})
        sfi_map = {}
        for block in sfi_result or []:
            if isinstance(block, dict) and "systemic_fragility_scores" in block:
                sfi_map = block.get("systemic_fragility_scores") or {}
                break
        if sfi_map:
            sample_max_sfi = float(max(sfi_map.values()))
            systemic_non_zero = sample_max_sfi > 0.0
    except Exception as exc:
        print(f"[ingestion] validation systemic query failed: {exc}")

    if top_bank:
        try:
            cascade = conn.runInstalledQuery(
                "cascade_simulation",
                {"start_bank": top_bank, "shock_amount": 150.0, "max_hops": 4},
            )
            for block in cascade or []:
                if isinstance(block, dict) and "AllBanks" in block:
                    affected = block.get("AllBanks") or []
                    cascade_multi = len(affected) >= 2
                    break
        except Exception as exc:
            print(f"[ingestion] validation cascade query failed: {exc}")

    return {
        "banks_created": bank_count,
        "edges_created": bank_edge_count,
        "sample_graph_stats": {
            "accounts": account_count,
            "bank_transfer_edges": bank_edge_count,
            "max_sfi": round(sample_max_sfi, 3),
            "dense_cluster": list(_RUNTIME.get("dense_cluster", [])),
        },
        "systemic_non_zero": systemic_non_zero,
        "cascade_multiple_banks_affected": cascade_multi,
        "confirmation": "Graph initialized with realistic dynamic data",
    }


def bootstrap_graph_if_empty() -> dict:
    conn = get_connection()
    existing_banks = _vertex_count(conn, "Bank")

    if existing_banks > 0:
        _hydrate_runtime_from_existing_graph(conn)
        return {
            "banks_created": existing_banks,
            "edges_created": _edge_count(conn, "BANK_TRANSFER"),
            "sample_graph_stats": {
                "accounts": _vertex_count(conn, "Account"),
                "bank_transfer_edges": _edge_count(conn, "BANK_TRANSFER"),
            },
            "confirmation": "Graph already initialized with dynamic data",
        }

    init = initialize_graph_data()
    network = generate_interbank_network()
    _RUNTIME["initialized"] = True

    summary = {
        "banks_created": init["banks_created"],
        "edges_created": network["edges_created"],
        "sample_graph_stats": {
            "accounts": init["accounts_created"],
            "bank_transfer_edges": network["edges_created"],
            "dense_cluster": network["dense_cluster"],
        },
        "confirmation": "Graph initialized with realistic dynamic data",
    }

    summary.update(validate_ingestion())
    return summary
