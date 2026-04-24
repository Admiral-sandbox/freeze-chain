#!/usr/bin/env python3
"""
Reset TigerGraph to 5-bank demo shape.
Clears all vertices and edges, then seeds with exactly:
  - 5 banks (Axis, HDFC, ICICI, SBI, Kotak)
  - 7 transfer edges
"""

from datetime import datetime

import pyTigerGraph as tg

# Connect to TigerGraph
conn = tg.TigerGraphConnection(
    host="http://localhost",
    graphname="FreezeChain",
    username="tigergraph",
    password="tigergraph"
)

print("Connected to TigerGraph FreezeChain graph")

# Wipe all vertices by ID for deterministic reset behavior
print("Clearing existing data...")
for v_type in ("Account", "Bank"):
    try:
        existing = conn.getVertices(v_type, limit=100000)
        ids = [v.get("v_id") for v in existing if v.get("v_id")]
        if ids:
            conn.delVerticesById(v_type, ids)
        print(f"✓ Cleared {len(ids)} {v_type} vertices")
    except Exception as e:
        # Some pyTigerGraph versions raise after delete due response parsing,
        # even though the deletion succeeded.
        if "deleted_vertices" in str(e):
            print(f"✓ Cleared existing {v_type} vertices")
        else:
            print(f"Note: could not clear {v_type}: {e}")

# Load exactly 5 banks with demo attributes (minimal schema)
banks = [
    {
        "bank_id": "bank_axis",
        "name": "Axis Bank",
        "total_assets": 8500.0,
        "confidence_score": 91.0,
        "trust_score": 0.85,
        "is_flagged": True,
        "pagerank_score": 0.15,
        "community_id": 0
    },
    {
        "bank_id": "bank_hdfc",
        "name": "HDFC Bank",
        "total_assets": 12000.0,
        "confidence_score": 67.0,
        "trust_score": 0.92,
        "is_flagged": True,
        "pagerank_score": 0.18,
        "community_id": 0
    },
    {
        "bank_id": "bank_icici",
        "name": "ICICI Bank",
        "total_assets": 9800.0,
        "confidence_score": 31.0,
        "trust_score": 0.91,
        "is_flagged": False,
        "pagerank_score": 0.16,
        "community_id": 1
    },
    {
        "bank_id": "bank_sbi",
        "name": "SBI",
        "total_assets": 25000.0,
        "confidence_score": 12.0,
        "trust_score": 0.93,
        "is_flagged": False,
        "pagerank_score": 0.25,
        "community_id": 1
    },
    {
        "bank_id": "bank_kotak",
        "name": "Kotak",
        "total_assets": 6200.0,
        "confidence_score": 45.0,
        "trust_score": 0.88,
        "is_flagged": False,
        "pagerank_score": 0.12,
        "community_id": 2
    },
]

print(f"Loading {len(banks)} banks...")
bank_vertices = [(b["bank_id"], b) for b in banks]
conn.upsertVertices("Bank", bank_vertices)
print(f"✓ {len(banks)} banks loaded")

# Load exactly 7 transfer edges (BANK_TRANSFER edge type)
now_ts = datetime.now().isoformat()
transfers = [
    ("bank_axis",  "bank_hdfc",  {"amount": 850.0,  "stress_level": 0.5, "timestamp": now_ts}),
    ("bank_hdfc",  "bank_icici", {"amount": 1200.0, "stress_level": 0.6, "timestamp": now_ts}),
    ("bank_icici", "bank_sbi",   {"amount": 2100.0, "stress_level": 0.2, "timestamp": now_ts}),
    ("bank_sbi",   "bank_kotak", {"amount": 450.0,  "stress_level": 0.1, "timestamp": now_ts}),
    ("bank_kotak", "bank_axis",  {"amount": 320.0,  "stress_level": 0.3, "timestamp": now_ts}),
    ("bank_hdfc",  "bank_sbi",   {"amount": 680.0,  "stress_level": 0.4, "timestamp": now_ts}),
    ("bank_icici", "bank_axis",  {"amount": 290.0,  "stress_level": 0.3, "timestamp": now_ts}),
]

print(f"Loading {len(transfers)} BANK_TRANSFER edges...")
edge_list = [(s, t, a) for s, t, a in transfers]
conn.upsertEdges("Bank", "BANK_TRANSFER", "Bank", edge_list)
print(f"✓ {len(transfers)} edges loaded")

# Verify
bank_count = conn.getVertexCount("Bank")
edge_count = conn.getEdgeCount("BANK_TRANSFER")

# Some pyTigerGraph builds can return stale zero counts on the direct connection.
# Cross-check using the project connection helper when needed.
if bank_count == 0 and edge_count == 0:
    try:
        from tigergraph.client import get_connection

        verify_conn = get_connection()
        bank_count = verify_conn.getVertexCount("Bank")
        edge_count = verify_conn.getEdgeCount("BANK_TRANSFER")
    except Exception:
        pass

print(f"\nVerification:")
print(f"  Total Banks: {bank_count}")
print(f"  Total BANK_TRANSFER edges: {edge_count}")

if bank_count == 5 and edge_count == 7:
    print("\n✅ Demo data reset successful: 5 banks, 7 edges")
else:
    print(f"\n⚠️  Expected 5 banks and 7 edges, got {bank_count} banks and {edge_count} edges")
