"""Bare Firecracker "branch" = pause + full snapshot + new FC process + snapshot load (resume).
Guest touches N MB (urandom into tmpfs) before branching. Sizes in MB on argv."""
import http.client, socket, subprocess, time, json, os, sys, statistics as st
ROOT = os.path.dirname(os.path.abspath(__file__)) + "/.."
B = f"{ROOT}/baselines"; W = os.environ.get("FCWORK", f"{B}/fc/work"); os.makedirs(W, exist_ok=True)
FC = f"{B}/bin/firecracker"

class UHTTP(http.client.HTTPConnection):
    def __init__(self, path): super().__init__("localhost"); self.path = path
    def connect(self): self.sock = socket.socket(socket.AF_UNIX); self.sock.connect(self.path)

def api(sock, method, path, body=None):
    c = UHTTP(sock); c.request(method, path, json.dumps(body) if body is not None else None,
                               {"Content-Type": "application/json"})
    r = c.getresponse(); data = r.read(); c.close()
    if r.status >= 300: raise RuntimeError(f"{method} {path}: {r.status} {data}")

def wait_sock(p):
    for _ in range(2000):
        if os.path.exists(p): return
        time.sleep(0.0005)
    raise RuntimeError("no socket " + p)

def start(name, log):
    s = f"{W}/{name}.sock"
    if os.path.exists(s): os.unlink(s)
    p = subprocess.Popen([FC, "--api-sock", s, "--level", "Error"], stdout=log, stderr=log, stdin=subprocess.DEVNULL)
    wait_sock(s); return p, s

def rootfs(mb):
    d = f"{B}/rootfs"
    with open(f"{d}/init", "w") as f:
        f.write(f"#!/bin/sh\nmount -t tmpfs -o size=4g tmpfs /tmp\n"
                f"head -c {mb}M /dev/urandom > /tmp/blob\necho PBX_READY > /dev/ttyS0\nwhile :; do sleep 1000; done\n")
    img = f"{W}/rootfs-{mb}.ext4"
    subprocess.run(["truncate", "-s", "64M", img], check=True)
    subprocess.run(["mkfs.ext4", "-q", "-F", "-E", "root_owner=0:0", "-d", d, img], check=True)
    return img

res = {}
for mb in [int(x) for x in sys.argv[1:]] or [64, 512, 2048]:
    img = rootfs(mb); lat = []
    for rep in range(int(os.environ.get("REPS", 5))):
        log = open(f"{W}/parent.log", "w")
        p, s = start("parent", log)
        api(s, "PUT", "/boot-source", {"kernel_image_path": f"{B}/fc/vmlinux",
            "boot_args": "console=ttyS0 reboot=k panic=1 pci=off quiet init=/init"})
        api(s, "PUT", "/drives/rootfs", {"drive_id": "rootfs", "path_on_host": img, "is_root_device": True, "is_read_only": True})
        api(s, "PUT", "/machine-config", {"vcpu_count": 1, "mem_size_mib": mb + 512})
        api(s, "PUT", "/actions", {"action_type": "InstanceStart"})
        while "PBX_READY" not in open(f"{W}/parent.log").read(): time.sleep(0.05)
        for f in ("snap", "mem"):
            if os.path.exists(f"{W}/{f}"): os.unlink(f"{W}/{f}")
        t0 = time.perf_counter()
        api(s, "PATCH", "/vm", {"state": "Paused"})
        api(s, "PUT", "/snapshot/create", {"snapshot_type": "Full", "snapshot_path": f"{W}/snap", "mem_file_path": f"{W}/mem"})
        c, cs = start("child", open(f"{W}/child.log", "w"))
        api(cs, "PUT", "/snapshot/load", {"snapshot_path": f"{W}/snap", "mem_backend": {"backend_type": "File", "backend_path": f"{W}/mem"}, "resume_vm": True})
        t1 = time.perf_counter()
        lat.append((t1 - t0) * 1e3)
        for q in (p, c): q.kill(); q.wait()
        print(f"  {mb} MB rep {rep}: {lat[-1]:.1f} ms", file=sys.stderr, flush=True)
    res[mb] = dict(median_ms=st.median(lat), all=sorted(lat))
    print(f"firecracker {mb:5d} MB  median={st.median(lat):.1f} ms  min={min(lat):.1f}", flush=True)
for f in ("snap", "mem"):
    if os.path.exists(f"{W}/{f}"): os.unlink(f"{W}/{f}")
json.dump(res, open(f"{ROOT}/results/branch-fc.json", "w"), indent=1)
