#!/usr/bin/env bash
# Fetch and prepare the rootless baselines used by bench/*-baselines.* and bench/branch-fc.py:
#   baselines/bin/{firecracker,runsc,gvisor-bin/}   Firecracker v1.19.0, gVisor release-20261230.0
#   baselines/fc/{vmlinux,rootfs.ext4,vm.json}      FC CI guest kernel 6.1.155 + Alpine 3.25.1 rootfs
#   baselines/rootfs/                               the same Alpine minirootfs (also used by gVisor)
#   baselines/gv/                                   OCI bundle for `runsc run` (/bin/true, read-only root)
# Needs: curl, tar, bzip2, mkfs.ext4 (e2fsprogs, for -d), python3. No root required.
set -euo pipefail
cd "$(dirname "$0")"; B=$PWD
FCV=v1.19.0
GVV=release-20261230.0
KERNEL=firecracker-ci/v1.15/x86_64/vmlinux-6.1.155
ALPINE=alpine-minirootfs-3.25.1-x86_64.tar.gz
mkdir -p dl bin fc rootfs

# Firecracker
[ -f dl/fc.tgz ] || curl -fsSL -o dl/fc.tgz "https://github.com/firecracker-microvm/firecracker/releases/download/$FCV/firecracker-$FCV-x86_64.tgz"
tar xzf dl/fc.tgz -C dl
(cd "dl/release-$FCV-x86_64" && grep -E "firecracker-$FCV-x86_64\$" SHA256SUMS | sha256sum -c -)
cp "dl/release-$FCV-x86_64/firecracker-$FCV-x86_64" bin/firecracker

# gVisor
[ -f dl/gvisor-x86_64.tar.bz2 ] || curl -fsSL -o dl/gvisor-x86_64.tar.bz2 "https://github.com/gvisor/gvisor/releases/download/$GVV/gvisor-x86_64.tar.bz2"
curl -fsSL -o dl/gvisor.SHA256SUMS "https://github.com/gvisor/gvisor/releases/download/$GVV/SHA256SUMS"
(cd dl && grep 'gvisor-x86_64.tar.bz2' gvisor.SHA256SUMS | sha256sum -c -)
tar xjf dl/gvisor-x86_64.tar.bz2 -C bin
chmod +x bin/firecracker bin/runsc

# Guest kernel + Alpine rootfs
[ -f fc/vmlinux ] || curl -fsSL -o fc/vmlinux "https://s3.amazonaws.com/spec.ccfc.min/$KERNEL"
A=https://dl-cdn.alpinelinux.org/alpine/v3.25/releases/x86_64
[ -f "dl/$ALPINE" ] || curl -fsSL -o "dl/$ALPINE" "$A/$ALPINE"
curl -fsSL -o "dl/$ALPINE.sha256" "$A/$ALPINE.sha256"
(cd dl && sha256sum -c "$ALPINE.sha256")
tar xzf "dl/$ALPINE" -C rootfs 2>/dev/null || true   # device nodes cannot be created unprivileged; harmless
printf '#!/bin/sh\n/bin/true\necho PBX_DONE > /dev/ttyS0\n/bin/busybox reboot -f\n' > rootfs/init
chmod +x rootfs/init
truncate -s 64M fc/rootfs.ext4
mkfs.ext4 -q -F -E root_owner=0:0 -d rootfs fc/rootfs.ext4
cat > fc/vm.json <<EOF
{
  "boot-source": {"kernel_image_path": "$B/fc/vmlinux",
    "boot_args": "console=ttyS0 reboot=k panic=1 pci=off i8042.noaux i8042.nomux i8042.dumbkbd quiet init=/init"},
  "drives": [{"drive_id": "rootfs", "path_on_host": "$B/fc/rootfs.ext4", "is_root_device": true, "is_read_only": true}],
  "machine-config": {"vcpu_count": 1, "mem_size_mib": 128}
}
EOF

# gVisor OCI bundle
mkdir -p gv && ln -sfn ../rootfs gv/rootfs && rm -f gv/config.json
(cd gv && ../bin/runsc spec -- /bin/true)
python3 - gv/config.json <<'PY'
import json, sys
p = sys.argv[1]; s = json.load(open(p))
s["process"]["terminal"] = False; s["root"]["readonly"] = True
json.dump(s, open(p, "w"), indent=1)
PY

bin/firecracker --version | head -1; bin/runsc --version | head -1
echo "baselines ready"
