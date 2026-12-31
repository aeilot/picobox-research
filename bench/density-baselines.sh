#!/usr/bin/env bash
# N idle sandboxes (alpine, sleeping init), MemAvailable drop per instance.
set -uo pipefail
cd "$(dirname "$0")/.."; B=$PWD/baselines; N=${1:-50}; W=${TMPDIR:-/tmp}/pbx-dens; mkdir -p "$W"
avail() { awk '/MemAvailable/{print $2}' /proc/meminfo; }
# firecracker: idle init
printf '#!/bin/sh\nwhile :; do sleep 1000; done\n' > "$B/rootfs/init"; chmod +x "$B/rootfs/init"
truncate -s 64M "$W/idle.ext4"; mkfs.ext4 -q -F -E root_owner=0:0 -d "$B/rootfs" "$W/idle.ext4"
sed -e "s#$B/fc/rootfs.ext4#$W/idle.ext4#" "$B/fc/vm.json" > "$W/idle.json"
sync; sleep 2; a0=$(avail); pids=()
for i in $(seq 1 "$N"); do "$B/bin/firecracker" --no-api --config-file "$W/idle.json" --level Error >/dev/null 2>&1 & pids+=($!); done
sleep 8; a1=$(avail); rss=$(ps -o rss= -p "$(IFS=,; echo "${pids[*]}")" | sort -n | awk '{a[NR]=$1} END{print a[int(NR/2)+1]}')
echo "firecracker N=$N  MemAvailable drop/inst=$(( (a0-a1)/N/1024 )) MiB  median RSS=$((rss/1024)) MiB  (guest mem_size 128 MiB)"
kill "${pids[@]}"; wait 2>/dev/null
# gvisor
R="$B/bin/runsc --rootless --network=none --ignore-cgroups --root=$W/runsc-root"
mkdir -p "$W/gvi"; ln -sfn "$B/rootfs" "$W/gvi/rootfs"; (cd "$W/gvi" && "$B/bin/runsc" spec -- /bin/sleep 100000 && python3 -c '
import json; s=json.load(open("config.json")); s["process"]["terminal"]=False; s["root"]["readonly"]=True; json.dump(s,open("config.json","w"))')
sync; sleep 2; a0=$(avail)
for i in $(seq 1 "$N"); do $R run -detach -bundle "$W/gvi" "idle$i" >/dev/null 2>&1; done
sleep 5; a1=$(avail)
echo "gvisor      N=$N  MemAvailable drop/inst=$(( (a0-a1)/N/1024 )) MiB  running=$($R list -quiet | grep -c .)"
for i in $(seq 1 "$N"); do $R delete -force "idle$i" >/dev/null 2>&1; done
printf '#!/bin/sh\n/bin/true\necho PBX_DONE > /dev/ttyS0\n/bin/busybox reboot -f\n' > "$B/rootfs/init"; chmod +x "$B/rootfs/init"
rm -f "$W/idle.ext4"
