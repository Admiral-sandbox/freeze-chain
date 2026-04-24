# FreezeChain — Consensus Engine

Real-time inter-bank consensus engine using TigerGraph graph intelligence.

## Quick Start

### 1. TigerGraph (Docker)
```bash
chmod +x run_tigergraph.sh && bash run_tigergraph.sh
# Wait 180s, then:
chmod +x setup_schema.sh && bash setup_schema.sh
```

### 2. Backend
```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Health check: http://localhost:8000/health

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open: http://localhost:3000

## Mock Mode (no TigerGraph needed)
Set `MOCK_MODE=true` in `.env` to run with pre-built mock responses.

## Demo Flow
1. Open http://localhost:3000
2. Select a scenario (Mule Chain recommended)
3. Click "Run Simulation"
4. Watch the graph light up, signals arrive, consensus meter climb
5. When overlap triggers — banner fires and meter spikes

## API Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | /api/v1/signal | Submit a bank risk signal |
| GET  | /api/v1/consensus/{id} | Get consensus score |
| GET  | /api/v1/graph/{id} | Get graph subgraph |
| GET  | /api/v1/evidence/{src}/{tgt} | Get evidence path |
| POST | /api/v1/simulate?scenario= | Run simulation |
| WS   | /ws/live | Real-time updates |

## Scenarios
- `mule_chain` — Linear A→B→C→mule transfer chain
- `ring_network` — Circular fund rotation between 6 accounts
- `rapid_burst` — 15+ transfers in 2 hours from one account
