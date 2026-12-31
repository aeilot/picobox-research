# Picobox: a partial reproduction on an AMD laptop

An independent, partial reproduction of
**"PicoVMs: Deterministic, Branchable Agent Environments via Kernel–VMM Co-Design"**
(Zhong, Liao, Hao, Arpaci-Dusseau, Arpaci-Dusseau; [arXiv:2612.16603](https://arxiv.org/abs/2612.16603) v2),
using the released [picovm/picobox](https://github.com/picovm/picobox) **v0.1.1** (`pbox e5be875`, prebuilt musl binaries).

The paper evaluates on Intel Xeon servers. Everything here was run on a single **AMD** laptop, so this also checks whether the determinism claims hold on AMD SVM.

**TL;DR.**
- Picobox's own numbers reproduce: the cold start was 1.58 ms here, the same as the paper's.
- Record/replay is deterministic on AMD too: the syscall sequences match exactly, and instruction counts agree to within about 20 ppb.
- Against rootless bare Firecracker and gVisor on the same machine, Picobox is:
  - 8–29× faster to cold-start,
  - 50–200× faster to branch,
  - 25–80× denser when idle,
  - 4–9× faster on a filesystem/exec workload.

## Setup

| | This reproduction | Paper |
|---|---|---|
| CPU | AMD Ryzen 7 7445HS, 6C/12T, laptop on AC | 2× Intel Xeon Silver 4314, 64 threads |
| Memory | 14 GiB | 256 GB |
| Host OS | Arch Linux, kernel 7.3.8, KVM, THP `always` | Ubuntu 24.04, Linux 7.0 |
| CPU frequency | `amd-pstate-epp`, governor and EPP = `performance` | n/a |
| perf | `kernel.perf_event_paranoid=1` (needed for `--stat` instruction counts and `--trace`) | n/a |

Cold start, branch, tmpfs Firecracker branch and busybox workload timings were taken with the `performance` governor; their earlier `powersave` runs are in `results/powersave/`. The density/launch-throughput runs, the NVMe Firecracker branch runs and the first 2 GB branch run (4.7 ms) used `powersave`. The governor was switched around the time of the `pip install` live/replay runs, so treat that ratio as approximate.

## Picobox alone

| Experiment | Paper | This machine | Script / data |
|---|---|---|---|
| Cold start of `true` (alpine), pbox-reported `wall_us` | 1.58 ms | median **1.58 ms** (p10 1.27, p90 2.17, n=300) | `bench/coldstart.sh`, `results/coldstart-alpine.csv` |
| Cold start of `true` (python:3-slim) | — | median 2.00 ms | `results/coldstart-python_3-slim.csv` |
| Same, whole CLI process timed externally | — | median 3.4 ms (alpine) | `ext_us` column |
| Branch, 64 MB touched | 2.3 ms | median **0.91 ms** | `bench/branch.py`, `results/branch*.json` |
| Branch, 512 MB touched | 2.5 ms | median **1.24 ms** | same |
| Branch, 2 GB touched | 3.4 ms | median **4.7 ms** in the first run; **10.8–14.2 ms** in 4 later runs (see [the 2 GB anomaly](#the-2-gb-branch-anomaly)) | same, `bench/branch-thp.py` |
| Idle footprint | 0.99 MB/env | **0.63–0.64 MiB/env** (drop in MemAvailable, at 1,000 and 4,000 envs); 1.78 MiB RSS per server, shared pages included | `bench/density.sh`, `results/density*.txt` |
| Launch throughput | 853/s (64 threads) | 473–521/s (**sequential** CLI calls, one thread) | same |
| Replay: output | identical | identical md5 across every replay of two programs: one with no network (5 replays) and one with network (3 replays). `pip install` output was not compared, only its instruction counts | `results/replay2/`, `results/replay-net/` |
| Replay: syscall trace | identical | syscall sequences of 810 and 2,730 calls, 3 replays each: index, virtual time, arguments and return values **all identical** | `results/replay*/*.trace*` |
| Replay: instruction count | identical | ±2 out of 5.46×10⁸; ~500 out of 2.95×10¹⁰ (~17 ppb). Per syscall, 0.5–0.8 % of entries differ by exactly 1 instruction | same |
| Replay speed (`pip install requests numpy`) | 0.69× of live | live 6.6–9.7 s, replay 3.0 s, so **~0.45×** | `results/replay-pip/` (journals not committed: ~18 MB each) |
| Journal size (pip) | median 119 MB (CLI suites) | 18 MB, almost all of it downloaded wheels | same |

The instruction-count jitter matches the caveat in picobox's `docs/running.md`. There, a host interrupt that lands during a `rep` string instruction can count it twice, so replays agree "to within ~1 ppm".

## Baselines (same machine, rootless)

- **Firecracker v1.19.0**: FC CI guest kernel 6.1.155, 1 vCPU, Alpine 3.25.1 ext4 rootfs, `--no-api`.
- **gVisor release-20261230.0**: `runsc --rootless --network=none`, default systrap platform, same Alpine rootfs.
- **Picobox**: the `alpine` image.
- Cold-start and workload times cover the whole process and are measured from outside it. Branch times are measured around the client/API calls.

| Experiment | Picobox | gVisor | Firecracker | Paper (bare FC / gVisor) |
|---|---|---|---|---|
| Cold start of `true` (median, n=100) | **2.8 ms** | 23.8 ms (8.4×) | 82.1 ms (29×) | FC 156 ms |
| Branch, 64 MB touched | **0.91 ms** | needs root | 146 ms (160×) | FC 171 / gVisor 221 ms |
| Branch, 512 MB touched | **1.24 ms** | needs root | 255 ms (205×) | FC 335 / gVisor 717 ms |
| Branch, 2 GB touched | **~12 ms** | needs root | 625 ms (~50×) | FC 862 / gVisor 2,229 ms |
| Idle footprint per instance | **0.64 MiB** | 17 MiB | 50 MiB (128 MiB guest) | VM runtimes 68–271 MB, Docker 13 MB |
| busybox workload, net of each system's `true` | **53 ms** | 488 ms (9.2×) | 211 ms (4.0×) | FS up to 9.6× faster than Kata-FC |

Notes:
- **Firecracker branch** (`bench/branch-fc.py`):
  - Steps: pause → full snapshot → start a new FC process → load the snapshot and resume. Guest memory is the touched size + 512 MB.
  - Snapshot files **must be on tmpfs**. On NVMe, dirty-page writeback throttling dominates: medians of 4.4 s at 64 MB and 34 s at 2 GB (`results/branch-fc-nvme.*`).
  - The paper's 256 GB host keeps snapshots in page cache, so tmpfs is the closer match.
- **gVisor branch**: in rootless mode `runsc checkpoint` works, but `runsc restore` refuses with "Rootless mode not supported".
- **busybox workload** (`bench/workload-baselines.sh`), all in `/tmp` (tmpfs, or Picobox's in-memory writable layer):
  - create and read back 3,000 small files,
  - write and read back a 256 MB file,
  - fork/exec `/bin/true` 200 times.
- **Bare runtimes, not Kata.** These are bare FC and bare runsc, with no Kata, Docker or containerd on top. Cold starts are therefore an order of magnitude lower than the paper's Kata-FC (1.8 s), and the speedups are smaller than the paper's Kata speedups. Compare with the paper's *bare FC* column.

## Observations

1. **Determinism holds on AMD.** Syscall-level traces match exactly, and instruction counts stay within the documented ppm bound. RDTSC trapping and RDRAND/RDSEED masking were not tested in isolation.
2. **Live runs are already deterministic when there is no external input.** Two independent *live* runs (neither a replay) gave the same `random.random()`, `time.time()`, `id()`, `hash()`, and the same hash over four interleaved threads.
3. **The wall clock only advances on external events.** With no external input, `time.time()` sits at a fixed epoch about 12 days behind real time. The first network hypercall jumps it to host time (Lamport-style). This is consistent with the paper's "4 wall-clock checks broken by virtual clocks" failures.
4. **Never trust in-guest timing.** For example, `dd` reports 47.8 GB/s, because it measures against the virtual clock. Every number here was timed from the host.
5. **Replay is faster than live** (0.45×) because it never waits on the network. The paper's 0.69× covers its CLI benchmark suites, a different workload mix; this is a single `pip install`.
6. **The v0.1.1 Python API differs from the `main` docs.** There is no `picobox.create`; use `picobox.run(image, entrypoint="")` to get an idle `Env`.

## The 2 GB branch anomaly

The 2 GB branch measured 4.7 ms in the first run but 10.8–14.2 ms in every later run (4 runs). Over the same period the 64 MB and 512 MB cases got slightly *faster*.

Picobox branches with a host `fork()`. Its cost therefore scales with the number of page-table entries, which depends on how much guest RAM is backed by transparent huge pages. A standalone microbenchmark (`bench/forkbench.c`) measures `fork()` of a process holding N MB of touched anonymous memory:

| Touched | THP-backed | `fork()` mean |
|---|---|---|
| 2,048 MB | 100 % | 0.71 ms |
| 2,048 MB | 0 % | 29.3 ms |
| 3,072 MB | 91 % (2,794 MB) | 5.2 ms |
| 3,072 MB | 0 % | 44.0 ms |

Even a small share of 4 KiB pages dominates the cost. In the slow runs, the Picobox server had 3.1 GB RSS, of which 2.6 GB was THP-backed. The remaining ~0.5 GB of small pages alone costs about 7 ms of `fork()`.

The likely explanation is that host memory became fragmented between the two runs, after thousands of Firecracker/gVisor/Picobox launches, so less guest RAM was THP-backed. The governor switch was probably not the cause. This has not been confirmed with an A/B run, for example after `echo 1 > /proc/sys/vm/compact_memory`.

In practice, Picobox's large-environment branch latency depends on whether the host can supply huge pages.

## Differences from the paper

- A laptop CPU on a single socket with 14 GiB of RAM, so density was tested up to 4,000 envs and branches up to 2 GB.
- Branch latency is the round-trip time of `Env.branch()` in the Python client. The paper may time it differently.
- "Touched" memory is half a file in the writable layer and half anonymous memory held by a background Python process.
- No Kata, Docker or Podman baselines, and none of the 1,067-task compatibility suite.

## Reproducing

```sh
# Picobox (x86-64 Linux >= 6.8 with /dev/kvm)
curl -fsSL https://github.com/picovm/picobox/releases/download/v0.1.1/pbox-x86_64-linux.tar.gz | tar xz -C ~/.local/bin
python3 -m venv .venv && .venv/bin/pip install picovm==0.1.1
sudo sysctl kernel.perf_event_paranoid=1                                         # for --stat / --trace
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor

# Picobox experiments (run from the repo root)
bench/coldstart.sh alpine 300 && python3 bench/summ.py results/coldstart-alpine.csv
.venv/bin/python bench/branch.py 64 512 2048
bench/density.sh 1000 alpine

# Baselines (rootless; downloads ~400 MB into baselines/)
baselines/setup.sh
bench/coldstart-baselines.sh 100
mkdir -p /dev/shm/pbx-fc && FCWORK=/dev/shm/pbx-fc REPS=5 python3 bench/branch-fc.py 64 512 2048
bench/density-baselines.sh 50
bench/workload-baselines.sh 10

# fork() / THP microbenchmark
gcc -O2 -o forkbench bench/forkbench.c && ./forkbench 2048 1 && ./forkbench 2048 0
```

## Layout

```
bench/       benchmark scripts (shell, Python, C)
baselines/   setup.sh; everything else under it is downloaded/generated and git-ignored
results/     raw CSV/JSON/text outputs, journals, and syscall traces
results/powersave/  earlier runs with the powersave governor
browser-tasks/      separate study: browser-agent task survey, full-scale replay and write interception (has its own README)
docs/browser-engine-direction.md  discussion summary, in Chinese: from Picobox to a custom browser engine
```

## Still to do

- Confirm the THP explanation with an A/B run (compact memory, or `MADV_NOHUGEPAGE` vs default) and a governor A/B.
- Measure the deferred copy-on-write cost after a branch (paper: overwriting 64 MB takes 99 ms after a branch vs 10 ms before).
- Root-only baselines: gVisor checkpoint/restore, Docker, Podman, Kata.
