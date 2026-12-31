#!/usr/bin/env bash
# Launch N idle detached environments, then measure host memory delta and per-server RSS.
set -euo pipefail
N=${1:-1000}; IMG=${2:-alpine}
avail() { awk '/MemAvailable/{print $2}' /proc/meminfo; }
a0=$(avail); t0=$(date +%s%N)
names=()
for i in $(seq 1 "$N"); do names+=("$(pbox run -d --no-publish --entrypoint "" "$IMG")"); done
t1=$(date +%s%N); sleep 3; a1=$(avail)
pbox ps --json > results/density-ps.json
python3 - "$N" "$a0" "$a1" "$t0" "$t1" <<'PY'
import json,sys,statistics as st
N,a0,a1,t0,t1=map(int,sys.argv[1:])
rs=[json.loads(l)["memory"] for l in open("results/density-ps.json") if l.strip()]
print(f"launched {N} in {(t1-t0)/1e9:.1f}s ({N/((t1-t0)/1e9):.0f}/s, sequential CLI)")
print(f"servers listed={len(rs)}  median RSS={st.median(rs)/2**20:.2f} MiB")
print(f"MemAvailable drop={(a0-a1)/1024:.0f} MiB -> {(a0-a1)/1024/N:.2f} MiB/env")
PY
for n in "${names[@]}"; do pbox stop "$n" >/dev/null 2>&1 & done; wait
echo "left running: $(pbox ps --json | grep -c . || true)"
