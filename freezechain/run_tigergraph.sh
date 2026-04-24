#!/bin/bash
# run_tigergraph.sh — run once to start TigerGraph Community Edition

set -e

echo "Pulling TigerGraph 4.2.2..."
docker pull tigergraph/tigergraph:4.2.2

echo "Starting container..."
docker run -d \
  --name tg-community \
  --ulimit nofile=1000000:1000000 \
  -p 14022:22 \
  -p 9000:9000 \
  -p 14240:14240 \
  tigergraph/tigergraph:4.2.2

echo "Waiting 180s for TigerGraph to initialise..."
sleep 180

echo "Checking status..."
docker exec tg-community gadmin status

echo ""
echo "GraphStudio: http://localhost:14240"
echo "REST API:    http://localhost:9000"
echo ""
echo "Run next: bash setup_schema.sh"
