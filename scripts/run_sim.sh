#!/bin/bash
# ============================================================
# Doorstep Troll Robot — Simulation mode startup script
# Launches UNIT-7 without a real camera for development / testing.
# Usage: ./scripts/run_sim.sh
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[run_sim.sh] Starting UNIT-7 in SIMULATION mode..."
export SIMULATION_MODE=true

exec "$SCRIPT_DIR/run.sh" --sim "$@"
