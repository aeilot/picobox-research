#!/usr/bin/env bash
# Same busybox workload in each sandbox (alpine, 1 vCPU), timed externally; minus each system's `true` cold start.
set -uo pipefail
cd "$(dirname "$0")/.."; B=$PWD/baselines; N=${1:-10}; W=${TMPDIR:-/tmp}/pbx-wl; mkdir -p "$W"
WL='cd /tmp; i=0; while [ $i -lt 3000 ]; do echo hello > f$i; i=$((i+1)); done; cat f* > /dev/null; rm f*; dd if=/dev/zero of=big bs=1M count=256 2>/dev/null; cat big > /dev/null; rm big; i=0; while [ $i -lt 200 ]; do /bin/true; i=$((i+1)); done'
echo "$WL" > "$W/wl.sh"
OUT=results/workload-baselines.csv; echo "system,mode,i,ms" > "$OUT"
t() { local s=$1 m=$2; shift 2; "$@" >/dev/null 2>&1; for i in $(seq 1 "$N"); do t0=$(date +%s%N); "$@" >/dev/null 2>&1 || echo "$s $m failed" >&2; echo "$s,$m,$i,$(( ($(date +%s%N)-t0)/1000000 ))" >> "$OUT"; done; }
# picobox
t picobox true pbox run alpine true
t picobox wl   pbox run alpine sh -c "$WL"
# gvisor (tmpfs /tmp)
mkdir -p "$W/gv"; ln -sfn "$B/rootfs" "$W/gv/rootfs"; cp "$W/wl.sh" "$B/rootfs/wl.sh"
for m in true wl; do mkdir -p "$W/gv-$m"; ln -sfn "$B/rootfs" "$W/gv-$m/rootfs"; rm -f "$W/gv-$m/config.json"; done
(cd "$W/gv-true" && "$B/bin/runsc" spec -- /bin/true); (cd "$W/gv-wl" && "$B/bin/runsc" spec -- /bin/sh /wl.sh)
for m in true wl; do python3 -c '
import json,sys; p=sys.argv[1]; s=json.load(open(p)); s["process"]["terminal"]=False; s["root"]["readonly"]=True
s["mounts"].append({"destination":"/tmp","type":"tmpfs","source":"tmpfs","options":["size=1g"]}); json.dump(s,open(p,"w"))' "$W/gv-$m/config.json"; done
R="$B/bin/runsc --rootless --network=none --ignore-cgroups --root=$W/runsc-root"
t gvisor true sh -c "$R run -bundle $W/gv-true x\$\$"
t gvisor wl   sh -c "$R run -bundle $W/gv-wl x\$\$"
# firecracker (tmpfs /tmp, init runs workload then reboots)
for m in true wl; do
  if [ $m = wl ]; then body='mount -t tmpfs -o size=1g tmpfs /tmp; /bin/sh /wl.sh'; else body='/bin/true'; fi
  printf '#!/bin/sh\n%s\n/bin/busybox reboot -f\n' "$body" > "$B/rootfs/init"
  truncate -s 64M "$W/$m.ext4"; mkfs.ext4 -q -F -E root_owner=0:0 -d "$B/rootfs" "$W/$m.ext4"
  sed -e "s#$B/fc/rootfs.ext4#$W/$m.ext4#" -e 's/"mem_size_mib": 128/"mem_size_mib": 1536/' "$B/fc/vm.json" > "$W/$m.json"
  t firecracker $m "$B/bin/firecracker" --no-api --config-file "$W/$m.json" --level Error
done
printf '#!/bin/sh\n/bin/true\necho PBX_DONE > /dev/ttyS0\n/bin/busybox reboot -f\n' > "$B/rootfs/init"; rm -f "$B/rootfs/wl.sh" "$W"/*.ext4
python3 - "$OUT" <<'PY'
import csv,sys,statistics as st,collections
d=collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[1])): d[(r["system"],r["mode"])].append(int(r["ms"]))
net={}
for s in ("picobox","gvisor","firecracker"):
    tr,wl=st.median(d[(s,"true")]),st.median(d[(s,"wl")]); net[s]=wl-tr
    print(f"{s:12s} true={tr:7.1f} ms  workload={wl:7.1f} ms  net={net[s]:7.1f} ms  ({net[s]/net['picobox']:.2f}x picobox)")
PY
