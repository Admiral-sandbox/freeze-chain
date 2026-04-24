# CURSOR PROMPT — FreezeChain Remaining Work

Paste this into Cursor's chat (Claude Sonnet). The base code is already written.
Work through each task in order. Each task is self-contained and small.

---

## CONTEXT (read once, don't re-summarise)

Project: FreezeChain — real-time inter-bank consensus engine.
NOT a fraud detector. A coordination protocol using TigerGraph graph traversal.

Stack:
- Backend: FastAPI + pyTigerGraph (Python), port 8000
- Frontend: Next.js 14 + Tailwind + Framer Motion, port 3000
- DB: TigerGraph 4.2.2 (Docker), port 9000
- WebSocket: /ws/live — backend pushes JSON after every signal

All base files exist. Tasks below are additions/fixes only.

---

## TASK 1 — Fix missing __init__.py files

Create these two empty files (they're missing and will cause import errors):

`backend/routes/__init__.py` — already exists, skip
`backend/tigergraph/__init__.py` — already exists, skip

Create this one:
`backend/simulation/__init__.py`:
```python
from .ws_manager import manager
from .engine import run_scenario
```

Verify `backend/services/__init__.py` exists with:
```python
from .consensus_service import process_signal
```

---

## TASK 2 — Add bank seeding to simulation startup

Open `backend/simulation/engine.py`.

At the top of `run_scenario()`, the code calls `tg.seed_bank(...)` and `tg.seed_account(...)`.
These functions exist in `backend/tigergraph/queries.py`.

Add one missing function to `backend/tigergraph/queries.py` — insert after `seed_transfer`:

```python
def seed_all_banks():
    """Seeds the 3 demo banks into TigerGraph on startup."""
    for b in [
        ("AXIS-001",  "Axis Bank",  0.88),
        ("HDFC-001",  "HDFC Bank",  0.92),
        ("ICICI-001", "ICICI Bank", 0.85),
    ]:
        seed_bank(b[0], b[1], b[2])
```

Then in `backend/main.py`, add a startup event that calls `seed_all_banks()`:

```python
from contextlib import asynccontextmanager
from tigergraph.queries import seed_all_banks

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        seed_all_banks()
    except Exception as e:
        print(f"[startup] TG seed skipped (mock mode or not ready): {e}")
    yield

# Change:  app = FastAPI(title=...)
# To:      app = FastAPI(title=..., lifespan=lifespan)
```

---

## TASK 3 — Add MOCK_MODE simulation that fires WebSocket events

When `MOCK_MODE=true`, `run_scenario()` must still broadcast real WebSocket events
(so the frontend works without TigerGraph).

Open `backend/simulation/engine.py`.

Replace the body of `run_scenario` with this pattern:

```python
async def run_scenario(scenario_name: str):
    s = SCENARIOS.get(scenario_name)
    if not s:
        return {"error": "unknown scenario"}

    MOCK = os.getenv("MOCK_MODE", "false").lower() == "true"

    if not MOCK:
        # Seed banks + accounts + transfers into TigerGraph
        for b in BANKS:
            tg.seed_bank(b["bank_id"], b["name"], b["trust_score"])
        for i, acc_id in enumerate(s["accounts"]):
            bank = BANKS[i % len(BANKS)]
            tg.seed_account(acc_id, bank["bank_id"])
        for (src, dst, amt) in s["transfers"]:
            tg.seed_transfer(src, dst, amt, f"TXN-{uuid.uuid4().hex[:8]}")

    results = []
    primary_account = s["accounts"][0]
    mock_score = 0.0

    for idx, (bank_id, acc_id, conf, hop, evidence) in enumerate(s["signals"]):
        await asyncio.sleep(1.5)
        sig_id = f"SIG-{uuid.uuid4().hex[:8].upper()}"

        if not MOCK:
            tg.upsert_signal(sig_id, bank_id, acc_id, conf, hop, evidence)
            consensus = tg.run_consensus_engine(primary_account)
            overlap   = tg.run_overlap_detection(primary_account)
            graph_data = tg.get_graph_subgraph(primary_account)
        else:
            # Progressive mock scoring
            mock_score = min(95, mock_score + (conf * 100 * 0.6))
            overlap_triggered = idx >= 3
            consensus = {
                "consensus_score": round(mock_score, 1),
                "supporting_banks": list({sig[0] for sig in s["signals"][:idx+1]}),
                "total_signals": idx + 1,
            }
            overlap = {
                "consensus_triggered": overlap_triggered,
                "overlap_count": max(0, idx - 2),
            }
            graph_data = {
                "nodes": [{"id": a, "type": "account"} for a in s["accounts"]],
                "edges": [{"from": src, "to": dst, "amount": amt} for src, dst, amt in s["transfers"]],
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
            "overlap_count": overlap["overlap_count"],
            "graph": graph_data,
        }
        await manager.broadcast(json.dumps(payload))
        results.append(payload)

    return {
        "scenario": scenario_name,
        "steps": len(results),
        "final_score": results[-1]["consensus_score"] if results else 0,
    }
```

---

## TASK 4 — Fix GraphView SSR crash

Open `frontend/src/components/GraphView.tsx`.

The `react-force-graph-2d` dynamic import is correct but `width={undefined}` causes
a layout warning. Fix: wrap the ForceGraph2D in a `div` with a `ref` and pass the
measured pixel width explicitly.

Replace the ForceGraph2D JSX block with:

```tsx
import { useEffect, useRef, useCallback, useState } from 'react'

// inside component, add:
const containerRef = useRef<HTMLDivElement>(null)
const [width, setWidth] = useState(400)

useEffect(() => {
  const el = containerRef.current
  if (!el) return
  const ro = new ResizeObserver(() => setWidth(el.offsetWidth))
  ro.observe(el)
  return () => ro.disconnect()
}, [])

// replace the outer div with:
<div ref={containerRef} className="w-full rounded-xl overflow-hidden"
  style={{ height: 300, background: '#0d1117', border: '0.5px solid #2a2a2a' }}>
  {fgData.nodes.length === 0 ? (
    <div className="flex items-center justify-center h-full text-sm text-gray-600">
      Graph will appear after simulation starts
    </div>
  ) : (
    <ForceGraph2D
      ref={fgRef}
      graphData={fgData}
      nodeCanvasObject={nodeCanvasObject}
      nodeCanvasObjectMode={() => 'replace'}
      linkColor={() => '#2a2a2a'}
      linkWidth={0.8}
      linkDirectionalArrowLength={3}
      linkDirectionalArrowRelPos={1}
      linkDirectionalParticles={2}
      linkDirectionalParticleSpeed={0.004}
      linkDirectionalParticleColor={() => '#378ADD'}
      backgroundColor="#0d1117"
      width={width}
      height={300}
      cooldownTicks={80}
      onEngineStop={() => fgRef.current?.zoomToFit(400, 40)}
    />
  )}
</div>
```

---

## TASK 5 — Add BankTimeline component

Create `frontend/src/components/BankTimeline.tsx`:

```tsx
'use client'
import { motion } from 'framer-motion'
import { SignalEvent } from '@/lib/types'

const BANKS = [
  { id: 'AXIS-001',  name: 'Axis Bank',  color: '#378ADD' },
  { id: 'HDFC-001',  name: 'HDFC Bank',  color: '#7F77DD' },
  { id: 'ICICI-001', name: 'ICICI Bank', color: '#EF9F27' },
]

interface Props { signals: SignalEvent[] }

export default function BankTimeline({ signals }: Props) {
  const total = signals.length || 1

  return (
    <div className="flex flex-col gap-3">
      {BANKS.map(bank => {
        const bankSignals = signals.filter(s => s.bank_id === bank.id)
        const positions   = bankSignals.map((_, i) =>
          signals.findIndex(s => s === bankSignals[i])
        )

        return (
          <div key={bank.id} className="flex items-center gap-3">
            <span className="text-xs w-20 shrink-0" style={{ color: bank.color }}>
              {bank.name}
            </span>
            <div className="flex-1 relative h-2 rounded-full" style={{ background: '#1e1e1e' }}>
              {positions.map((pos, i) => (
                <motion.div
                  key={i}
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  className="absolute top-1/2 -translate-y-1/2 w-2.5 h-2.5 rounded-full"
                  style={{
                    left: `${(pos / total) * 100}%`,
                    background: bank.color,
                    transform: 'translate(-50%, -50%)',
                  }}
                />
              ))}
            </div>
            <span className="text-xs w-6 text-right" style={{ color: '#555' }}>
              {bankSignals.length}
            </span>
          </div>
        )
      })}
    </div>
  )
}
```

Then in `frontend/src/pages/index.tsx`, import and add BankTimeline:

```tsx
import BankTimeline from '@/components/BankTimeline'

// Add after the Evidence + Signals row div, before the Controls div:
<div className="rounded-xl p-4 mb-4" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
  <p className="text-[10px] text-gray-500 uppercase tracking-wide mb-3">Signal timeline</p>
  <BankTimeline signals={signals} />
</div>
```

---

## TASK 6 — Environment validation on backend start

Add `backend/utils/env_check.py`:

```python
import os, sys

REQUIRED = ["TG_HOST", "TG_PORT", "TG_GRAPH", "TG_USERNAME", "TG_PASSWORD"]

def validate_env():
    mock = os.getenv("MOCK_MODE", "false").lower() == "true"
    if mock:
        print("[env] MOCK_MODE=true — skipping TigerGraph env check")
        return
    missing = [k for k in REQUIRED if not os.getenv(k)]
    if missing:
        print(f"[env] ERROR: Missing env vars: {missing}")
        print("[env] Set MOCK_MODE=true to run without TigerGraph")
        sys.exit(1)
    print(f"[env] All required env vars present. Graph: {os.getenv('TG_GRAPH')}")
```

In `backend/main.py`, add at the very top after imports:

```python
from utils.env_check import validate_env
validate_env()
```

---

## TASK 7 — Final integration test

After completing Tasks 1–6, run this test sequence:

**Test A — Mock mode (no TigerGraph needed):**
```bash
# Terminal 1
cd backend && MOCK_MODE=true uvicorn main:app --port 8000 --reload

# Terminal 2
curl http://localhost:8000/health
# Expected: {"status":"ok","mock_mode":"true",...}

curl -X POST "http://localhost:8000/api/v1/simulate?scenario=mule_chain"
# Expected: {"scenario":"mule_chain","steps":6,"final_score": >0}
```

**Test B — Frontend:**
```bash
cd frontend && npm run dev
# Open http://localhost:3000
# Click "Run Simulation" — graph should populate, meter should animate
```

**Test C — Live TigerGraph (if Docker is running):**
```bash
# Set MOCK_MODE=false in .env
curl -X POST http://localhost:8000/api/v1/simulate?scenario=mule_chain
curl http://localhost:8000/api/v1/consensus/A-001
# Expected: consensus_score > 0, supporting_banks array populated
```

---

## KNOWN ISSUES TO WATCH FOR

1. `react-force-graph-2d` — if you get "window is not defined" during `npm run dev`,
   the dynamic import with `ssr: false` handles it. Do NOT remove the dynamic import.

2. pyTigerGraph `createSecret()` fails on fresh TG instance with no secrets.
   Fix: run once manually:
   ```bash
   docker exec -it tg-community gsql
   > CREATE SECRET s1
   > SHOW SECRET
   ```
   Copy the secret value into `.env` as `TG_SECRET=<value>`, then update
   `backend/tigergraph/client.py` to use `conn.getToken(os.getenv("TG_SECRET"))` instead
   of `createSecret()`.

3. GSQL `FOREACH` + `POST-ACCUM` combination — if TigerGraph throws a compile error
   on `01_network_discovery.gsql`, remove the `POST-ACCUM` block. It's redundant
   since `@visited` is set in the `ACCUM` block.

4. Framer Motion peer dep warning with React 18 — safe to ignore, it's a false positive.

5. If `npm install` fails on `react-force-graph-2d`, install separately:
   ```bash
   npm install react-force-graph-2d --legacy-peer-deps
   ```

---

## FILE MAP (what exists, what you're adding)

```
freezechain/
├── .env                          ✅ exists
├── run_tigergraph.sh             ✅ exists
├── setup_schema.sh               ✅ exists
├── gsql/
│   ├── schema/schema.gsql        ✅ exists
│   └── queries/
│       ├── 01_network_discovery  ✅ exists
│       ├── 02_consensus_engine   ✅ exists
│       ├── 03_overlap_detection  ✅ exists
│       └── 04_evidence_path      ✅ exists
├── backend/
│   ├── main.py                   ✅ exists  → Task 2, 6 add to it
│   ├── requirements.txt          ✅ exists
│   ├── tigergraph/
│   │   ├── __init__.py           ✅ exists
│   │   ├── client.py             ✅ exists
│   │   └── queries.py            ✅ exists  → Task 2 adds seed_all_banks()
│   ├── services/
│   │   ├── __init__.py           ✅ exists
│   │   └── consensus_service.py  ✅ exists
│   ├── simulation/
│   │   ├── __init__.py           ✅ exists
│   │   ├── ws_manager.py         ✅ exists
│   │   └── engine.py             ✅ exists  → Task 3 replaces run_scenario()
│   ├── routes/
│   │   ├── __init__.py           ✅ exists
│   │   ├── signals.py            ✅ exists
│   │   ├── consensus.py          ✅ exists
│   │   ├── simulation.py         ✅ exists
│   │   └── ws.py                 ✅ exists
│   └── utils/
│       └── env_check.py          ❌ missing → Task 6 creates it
└── frontend/
    ├── package.json              ✅ exists
    ├── next.config.js            ✅ exists
    ├── tailwind.config.js        ✅ exists
    ├── tsconfig.json             ✅ exists
    └── src/
        ├── styles/globals.css    ✅ exists
        ├── lib/
        │   ├── types.ts          ✅ exists
        │   └── api.ts            ✅ exists
        ├── hooks/
        │   ├── useWebSocket.ts   ✅ exists
        │   └── useConsensusStore.ts ✅ exists
        ├── pages/
        │   ├── _app.tsx          ✅ exists
        │   └── index.tsx         ✅ exists  → Task 5 adds BankTimeline
        └── components/
            ├── ConsensusMeter.tsx ✅ exists
            ├── SignalFeed.tsx     ✅ exists
            ├── GraphView.tsx      ✅ exists  → Task 4 fixes width
            ├── EvidenceChain.tsx  ✅ exists
            ├── SimControls.tsx    ✅ exists
            └── BankTimeline.tsx   ❌ missing → Task 5 creates it
```

---

## AFTER ALL TASKS COMPLETE

Demo sequence (60 seconds):
1. `http://localhost:3000` — 3 bank nodes visible, graph empty
2. Select "Mule Chain" → click "Run Simulation"
3. Signals arrive every 1.5s, graph populates, meter climbs
4. At signal 4 — overlap fires, red banner appears, score jumps
5. Evidence chain shows full A-001 → A-002 → A-004 → M-001 path
6. Final state: score ~87, 3 banks reporting, "consensus triggered"
