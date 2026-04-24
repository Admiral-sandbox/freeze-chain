from fastapi import APIRouter, HTTPException

from tigergraph import queries as tg

router = APIRouter(prefix="/api/v1", tags=["consensus"])


@router.get("/consensus/{account_id}")
def get_consensus(account_id: str):
    try:
        score = tg.run_consensus_engine(account_id)
        overlap = tg.run_overlap_detection(account_id)
        graph_data = tg.get_graph_subgraph(account_id, hops=2)
        connected = [n["id"] for n in graph_data.get("nodes", [])]
        return {
            **score,
            **overlap,
            "connected_accounts": connected,
        }
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Query error: {type(e).__name__}"
        ) from e


@router.get("/graph/{account_id}")
def get_graph(account_id: str, hops: int = 2):
    if not 1 <= hops <= 4:
        raise HTTPException(status_code=400, detail="hops must be 1–4")
    try:
        return tg.get_graph_subgraph(account_id, hops)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Query error: {type(e).__name__}"
        ) from e


@router.get("/evidence/{source}/{target}")
def get_evidence(source: str, target: str, max_hops: int = 5):
    try:
        return tg.run_evidence_path(source, target, max_hops)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Query error: {type(e).__name__}"
        ) from e
