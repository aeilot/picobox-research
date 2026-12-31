"""Branch latency vs touched memory (paper Table 3: 64 MB / 512 MB / 2 GB).
Touch memory by writing random data into the guest's in-memory writable layer,
plus an idle python holding an anonymous buffer, then time Env.branch() in-process."""
import picobox, time, statistics as st, sys, json
sizes = [int(x) for x in sys.argv[1:]] or [64, 512, 2048]
reps = 20
out = {}
for mb in sizes:
    env = picobox.run("python:3-slim", entrypoint="", memory="6g")
    if True:
        half = mb // 2
        r = env.exec(["sh", "-c", f"head -c {half}M /dev/urandom > /tmp/blob && "
            f"(python3 -c 'import os,time; b=bytearray(os.urandom({mb-half}<<20)); time.sleep(1e9)' >/dev/null 2>&1 &) && sleep 3 && "
            "grep -E 'MemTotal|MemFree' /proc/meminfo; ls -la /tmp/blob"])
        print(mb, "MB setup:", r.exit_code, r.stdout.decode().strip().replace("\n", " | "), file=sys.stderr)
        lat = []
        for _ in range(reps):
            t0 = time.perf_counter()
            b = env.branch()
            t1 = time.perf_counter()
            lat.append((t1 - t0) * 1e3)
            assert b.exec(["true"]).exit_code == 0
            b.stop()
        lat.sort()
        out[mb] = dict(median_ms=st.median(lat), min_ms=lat[0], p90_ms=lat[int(.9*reps)], all=lat)
        print(f"{mb:5d} MB  median={st.median(lat):.2f} ms  min={lat[0]:.2f}  p90={lat[int(.9*reps)]:.2f}", flush=True)
    env.stop()
json.dump(out, open("results/branch.json", "w"), indent=1)
