#!/bin/sh
set -e
LAT=${LATENCY_MS:-0}
JIT=${LATENCY_JITTER_MS:-0}
LOSS=${LOSS_PCT:-0}

if [ "$LAT" != "0" ] || [ "$JIT" != "0" ] || [ "$LOSS" != "0" ]; then
  # Apply netem delay/loss to eth0
  tc qdisc add dev eth0 root netem delay ${LAT}ms ${JIT}ms loss ${LOSS}% || true
  echo "[netem] applied delay=${LAT}ms jitter=${JIT}ms loss=${LOSS}%"
else
  echo "[netem] no shaping applied"
fi

exec "$@"
