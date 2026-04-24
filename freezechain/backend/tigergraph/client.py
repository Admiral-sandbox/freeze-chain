import os
from pathlib import Path
from urllib.parse import urlparse

import pyTigerGraph as tg
from dotenv import load_dotenv

# Project root (parent of backend/) — works regardless of uvicorn cwd.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

_conn = None


def get_connection():
    global _conn
    if os.getenv("MOCK_MODE", "false").lower() == "true":
        return None
    if _conn is not None:
        return _conn

    raw_host = os.getenv("TG_HOST", "http://localhost")
    port = os.getenv("TG_PORT", "9000")
    graph = os.getenv("TG_GRAPH", "FreezeChain")
    user = os.getenv("TG_USERNAME", "tigergraph")
    pwd = os.getenv("TG_PASSWORD", "tigergraph")
    secret = os.getenv("TG_SECRET", "")

    # pyTigerGraph appends restppPort to host; host must not already include :port.
    p = urlparse(raw_host if "://" in raw_host else f"http://{raw_host}")
    scheme = p.scheme or "http"
    if p.port is not None:
        port = str(p.port)
        host = f"{scheme}://{p.hostname}"
    else:
        host = f"{scheme}://{p.netloc.split('@')[-1]}" if p.netloc else f"{scheme}://localhost"

    _conn = tg.TigerGraphConnection(
        host=host,
        graphname=graph,
        username=user,
        password=pwd,
        restppPort=str(port),
    )

    try:
        if secret:
            _conn.getToken(secret, setToken=True)
        else:
            s = _conn.createSecret()
            _conn.getToken(s, setToken=True)
            print(f"[TG] Token obtained. Add to .env: TG_SECRET={s}")
    except Exception as e:
        print(f"[TG] Auth warning: {e} — retrying without token")

    return _conn
