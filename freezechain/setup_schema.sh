#!/bin/bash
# setup_schema.sh — installs schema + all GSQL queries into TigerGraph

set -e

# MSYS/Git-Bash: prevent /tmp and /home from being rewritten to Windows paths.
export MSYS2_ARG_CONV_EXCL='*'

GSQL_BIN=/home/tigergraph/tigergraph/app/cmd/gsql
GSQL_USER=tigergraph

echo "Installing schema..."
docker cp gsql/schema/schema.gsql tg-community:/tmp/schema.gsql
docker exec -u tigergraph tg-community "$GSQL_BIN" -u "$GSQL_USER" /tmp/schema.gsql

echo "Installing queries..."
for f in gsql/queries/*.gsql; do
  echo "  -> $f"
  base=$(basename "$f")
  docker cp "$f" "tg-community:/tmp/$base"
  docker exec -u tigergraph tg-community "$GSQL_BIN" -u "$GSQL_USER" "/tmp/$base"
done

for f in backend/gsql/*.gsql; do
  [ -e "$f" ] || continue
  echo "  -> $f"
  base=$(basename "$f")
  docker cp "$f" "tg-community:/tmp/$base"
  docker exec -u tigergraph tg-community "$GSQL_BIN" -u "$GSQL_USER" "/tmp/$base"
done

echo "Verifying..."
PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
curl -s "http://localhost:9000/gsql/v1/schema/graphs/FreezeChain" | "$PY" -c "
import sys, json
d = json.load(sys.stdin)
verts = len(d.get('VertexTypes', []))
edges = len(d.get('EdgeTypes', []))
print(f'  Vertices: {verts} (expected 4)')
print(f'  Edges:    {edges} (expected 7)')
"
echo "Schema ready."
