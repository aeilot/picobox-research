#!/usr/bin/env bash
# External wall time of "run /bin/true in a fresh sandbox, wait for exit", alpine rootfs, 1 vCPU.
set -uo pipefail
cd "$(dirname "$0")/.."
N=${1:-100}; B=baselines; S=${TMPDIR:-/tmp}/pbx-runsc-root
OUT=results/coldstart-baselines.csv; echo "system,i,ext_us" > "$OUT"
run() { # name, cmd...
  local name=$1; shift
  for _ in 1 2 3; do "$@" >/dev/null 2>&1; done
  for i in $(seq 1 "$N"); do
    t0=$(date +%s%N); "$@" >/dev/null 2>&1 || echo "$name run $i failed" >&2
    echo "$name,$i,$(( ($(date +%s%N)-t0)/1000 ))" >> "$OUT"
  done
}
run picobox pbox run alpine true
run gvisor sh -c "cd $B/gv && ../bin/runsc --rootless --network=none --ignore-cgroups --root=$S run -bundle . gv\$\$\$RANDOM"
run firecracker $B/bin/firecracker --no-api --config-file $B/fc/vm.json --level Error
python3 - "$OUT" <<'PY'
import csv,sys,statistics as st,collections
d=collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[1])): d[r["system"]].append(int(r["ext_us"])/1000)
base=st.median(d["picobox"])
for k,v in d.items():
    v.sort(); print(f"{k:12s} median={st.median(v):8.2f} ms  p10={v[len(v)//10]:8.2f}  p90={v[9*len(v)//10]:8.2f}  vs picobox={st.median(v)/base:6.1f}x")
PY
