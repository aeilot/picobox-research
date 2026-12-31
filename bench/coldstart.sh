#!/usr/bin/env bash
# Cold launch: `pbox run <image> true`, N times. Records pbox's own wall_us/vm_us
# and the externally measured process wall time (ns clock around the whole pbox call).
set -euo pipefail
IMG=${1:-alpine}; N=${2:-300}; OUT=${3:-results/coldstart-${IMG//[:\/]/_}.csv}
echo "i,wall_us,vm_us,ext_us" > "$OUT"
for _ in 1 2 3 4 5 6 7 8 9 10; do pbox run "$IMG" true >/dev/null; done   # warm up page cache
for i in $(seq 1 "$N"); do
  t0=$(date +%s%N)
  j=$(pbox run --stat=json "$IMG" true 2>&1 >/dev/null | tail -1)
  t1=$(date +%s%N)
  w=$(sed -E 's/.*"wall_us":([0-9]+).*/\1/' <<<"$j"); v=$(sed -E 's/.*"vm_us":([0-9]+).*/\1/' <<<"$j")
  echo "$i,$w,$v,$(( (t1-t0)/1000 ))" >> "$OUT"
done
echo "$OUT"
