#!/usr/bin/env bash
# Production Multi-Process ASGI Launcher for NewQuestionBank OMR
# Auto-tunes Gunicorn/Uvicorn workers safely based on host RAM & CPU cores.
# Override anytime via env vars: OMR_WEB_WORKERS, OMR_BATCH_WORKERS, PORT

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-/home/mahdi/miniconda3/envs/bigmodels/bin/python}"
GUNICORN_BIN="${GUNICORN_BIN:-/home/mahdi/miniconda3/envs/bigmodels/bin/gunicorn}"
PORT="${PORT:-5001}"

# Auto-detect CPU cores & RAM (GB) to pick safe multi-process worker count
CPU_CORES="$(nproc 2>/dev/null || echo 4)"
RAM_GB="$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo 2>/dev/null || echo 16)"

if [[ -z "${OMR_WEB_WORKERS:-}" ]]; then
  if (( RAM_GB >= 96 && CPU_CORES >= 32 )); then
    OMR_WEB_WORKERS=12
  elif (( RAM_GB >= 48 && CPU_CORES >= 16 )); then
    OMR_WEB_WORKERS=8
  elif (( RAM_GB >= 24 && CPU_CORES >= 8 )); then
    OMR_WEB_WORKERS=4
  else
    # Laptop / 14-16 GB RAM safe multi-process sweet spot (~5 GB RAM + ~1.3 GB VRAM)
    OMR_WEB_WORKERS=3
  fi
fi

export OMR_BATCH_WORKERS="${OMR_BATCH_WORKERS:-3}"
export DB_CONN_MAX_AGE="${DB_CONN_MAX_AGE:-60}"

echo "========================================================================"
echo "  OMR Production Multi-Process Server (Gunicorn + Uvicorn ASGI)"
echo "  Host Hardware : ${CPU_CORES} CPU threads | ${RAM_GB} GB RAM"
echo "  Workers       : ${OMR_WEB_WORKERS} independent processes x ${OMR_BATCH_WORKERS} CPU threads"
echo "  Bind Address  : http://0.0.0.0:${PORT}/"
echo "========================================================================"

cd "$BACKEND_DIR"
exec "$GUNICORN_BIN" config.asgi:application \
  -k uvicorn.workers.UvicornWorker \
  --workers "$OMR_WEB_WORKERS" \
  --timeout 300 \
  --graceful-timeout 60 \
  --keep-alive 15 \
  --access-logfile - \
  --error-logfile - \
  --bind "0.0.0.0:${PORT}"
