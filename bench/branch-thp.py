"""2 GB branch latency + how much of the server's anon memory is THP-backed."""
import picobox, time, statistics as st, json, subprocess, sys
mb = int(sys.argv[1]) if len(sys.argv) > 1 else 2048
env = picobox.run("python:3-slim", entrypoint="", memory="6g")
half = mb // 2
env.exec(["sh", "-c", f"head -c {half}M /dev/urandom > /tmp/blob && (python3 -c 'import os,time; b=bytearray(os.urandom({mb-half}<<20)); time.sleep(1e9)' >/dev/null 2>&1 &) && sleep 3"])
pid = next(json.loads(l)["pid"] for l in subprocess.run(["pbox", "ps", "--json"], capture_output=True, text=True).stdout.splitlines() if json.loads(l)["name"] == env.name)
roll = {l.split(":")[0]: l.split(":")[1].strip() for l in open(f"/proc/{pid}/smaps_rollup") if ":" in l}
lat = []
for _ in range(20):
    t0 = time.perf_counter(); b = env.branch(); lat.append((time.perf_counter() - t0) * 1e3); b.stop()
print(f"{mb} MB: Rss={roll['Rss']} AnonHugePages={roll['AnonHugePages']}  branch median={st.median(lat):.2f} ms")
env.stop()
