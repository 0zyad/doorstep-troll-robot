#!/bin/bash
# ============================================================
# Doorstep Troll Robot — Jetson startup script
# Usage: ./scripts/run.sh [--sim]
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/troll.log"

mkdir -p "$LOG_DIR"

# ── Check for simulation flag ────────────────────────────────
SIMULATION_MODE=false
for arg in "$@"; do
  if [[ "$arg" == "--sim" ]]; then
    SIMULATION_MODE=true
    echo "[run.sh] Simulation mode enabled"
  fi
done

export SIMULATION_MODE="$SIMULATION_MODE"

# ── Set PYTHONPATH ────────────────────────────────────────────
export PYTHONPATH="$PROJECT_DIR"

# ── Activate virtualenv if present ──────────────────────────
VENV_PATH="$PROJECT_DIR/venv"
if [[ -d "$VENV_PATH" ]]; then
  echo "[run.sh] Activating virtualenv: $VENV_PATH"
  source "$VENV_PATH/bin/activate"
else
  echo "[run.sh] No virtualenv found — using system Python"
fi

# ── Load .env if present ──────────────────────────────────────
if [[ -f "$PROJECT_DIR/.env" ]]; then
  echo "[run.sh] Loading .env"
  set -o allexport
  source "$PROJECT_DIR/.env"
  set +o allexport
fi

# Override SIMULATION_MODE from flag if set
if [[ "$SIMULATION_MODE" == "true" ]]; then
  export SIMULATION_MODE=true
fi

# ── Detect Jetson IP for iPad connection info ─────────────────
JETSON_IP=$(hostname -I 2>/dev/null | awk '{print $1}' || echo "localhost")
PORT="${PORT:-8000}"

echo "============================================================"
echo "  UNIT-7 Doorstep Troll Robot"
echo "  Project: $PROJECT_DIR"
echo "  Simulation: $SIMULATION_MODE"
echo "============================================================"
echo ""
echo "  iPad: open Safari and go to:"
echo "  http://$JETSON_IP:$PORT/"
echo ""
echo "  API docs: http://$JETSON_IP:$PORT/docs"
echo "  Log file: $LOG_FILE"
echo "============================================================"
echo ""

# ── Launch ───────────────────────────────────────────────────
cd "$PROJECT_DIR"

if [[ "$SIMULATION_MODE" == "true" ]]; then
  python -m app.main --sim 2>&1 | tee -a "$LOG_FILE"
else
  python -m app.main 2>&1 | tee -a "$LOG_FILE"
fi
