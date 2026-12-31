# Browser-agent tasks: survey and replay pilot

Goal: extend the PicoVMs workload study (§2.2, 1,081 CLI tasks) to browser agents.
The survey, in Chinese, is [`survey.md`](survey.md). This file is the hand-off for continuing the pilot on another machine.

## Status (2026-12-31)

- **Done:** task survey (7,799 tasks from 9 benchmarks, read one by one): [`survey.md`](survey.md).
- **Done:** full-scale replay: [`replay/`](replay). 1,995 of 2,195 WebArena-Infinity trajectories pass the official verifier, covering 1,026 tasks. On one core, launch takes 1.96 times as long as on two, and the task actions 1.26 times.
- **Done:** holding write requests before they are sent, on all 1,995 scripts ([`replay/`](replay)) and on hard cases ([`intercept/`](intercept)).
- **Partly done:** CPU and memory by process, thread and module: [`profile/`](profile), 39 tasks. The run over all 981 tasks is still open.
- **Done, superseded:** the 28-task pilot below. It ran without the apps' fonts. On the AMD laptop (224 of 224 runs valid) launch was 1.90 and actions 1.24 (1.16–1.30): [`results/amd-28/summary.txt`](results/amd-28/summary.txt).

**The rest of this file describes the pilot in `pilot/`.** For new work use `replay/`.

## Continue on a new machine

Needs Docker with cgroup v2, git, Python 3 and about 1.5 GB of disk. No Python packages, API keys or KVM.
The images exist for amd64 and arm64; both have been tried.

```sh
git clone https://github.com/aeilot/picobox-research.git
cd picobox-research/browser-tasks/pilot
./setup.sh                      # apps at a pinned commit, plus two images
python3 qualify.py              # ~2 min; expect about 27 of 31, writes out/compiled.json
lscpu -e                        # pick CPUs: TWO_CPUS must be two physical cores, not SMT siblings
ONE_CPU=3 TWO_CPUS=3,4 SERVER_CPU=1 python3 full.py    # ~15 min at 4 repeats; re-run to resume
python3 analyze.py
```

- Keep the machine otherwise idle and use the `performance` governor.
- With rootless Docker, `--cpuset-cpus` works only if the cpuset controller is delegated. Check that `nproc` in the results is 1 and 2.
- `full.py` runs one browser at a time on purpose: parallel runs would disturb the timing.
- Read the A/A line of `analyze.py` first. It splits the 2-core repeats in two halves, which should give 1.0. A 1-vs-2-core difference inside that spread is not a result.

## What is measured

- A fresh browser container per run: headless Chromium plus the Node Playwright driver, pinned with `cpuset`. The web app runs in its own container on another CPU and is not counted.
- The network is internal, so the downloaded apps have no internet access.
- After every action the driver waits two animation frames and takes an accessibility snapshot, as Playwright MCP agents do. There is no model and no think time.
- Memory is `anon + shmem` of the browser container, sampled every 50 ms. CPU is `cpu.stat`. In the first repeat, memory and CPU are also read after 2 s idle.

## Partial data (`results/mac-partial/`)

Apple Silicon Mac, OrbStack (10 vCPUs, 12 GB). The host was busy with other applications, with a load average of 20–50.
110 valid runs; two full repeats of 26 tasks. Medians:

| | 1 core | 2 cores | Ratio (95 % CI) | A/A, should be 1.0 |
| --- | ---: | ---: | --- | --- |
| Browser launch | 488 ms | 311 ms | 1.58 (1.49–1.64) | 0.88 (single tasks 0.31–2.32) |
| Task actions | 497 ms | 459 ms | 1.05 (1.01–1.10) | 1.00 (0.54–1.39) |
| Launch + task | | | 1.24 (1.22–1.36) | 0.95 (0.36–1.68) |

- **Speed-up:** hypothesis only. It suggests the second core helps launch far more than the actions, but the A/A check is off by up to 12 % and rests on two repeats.
- **Memory:** peak 291 MB (272–337 MB at 1 core). It stays at about 97 % of the peak during the actions and does not drop after 2 s idle. The CLI tasks in the paper average 44 % of their peak. These apps are light; live sites peaked at 835–2,057 MiB in ARIES-browser-bench.

## Known problems

1. **Fixed, not re-tested: clicks before a debounced list re-rendered.** `handshake…task_e10` passed qualification but failed all 4 timed runs, because it saved the wrong job. The driver now locates elements by recorded path *and* recorded `id`/`data-*` attributes, so Playwright waits for the right one.
2. **Four trajectories do not replay.** Three stop at an element that cannot be found; `gmail…task_h35` runs to the end but leaves the wrong state. `results/mac-partial/qualify.json` has the reasons.
3. **Tasks are short** (about 0.5 s of actions), so launch time weighs heavily in the total. Report launch and actions separately.
4. **The driver is part of the measurement:** Node uses about 40 % of the CPU time.

## Next

1. Add syscall counts (`strace -f -c`) to compare with Finding 1.
2. Run the same scripts on Picobox itself (one vCPU), then record and replay.
3. Add heavier pages: WARC-Bench archives and recorded live sites.

## Files

```
survey.md               the survey
census/                 fetch.sh downloads the public task lists; lexbench.py and census.py print the survey's numbers
pilot/pick.py           re-creates the sample (writes hist/ and selected.json)
pilot/convert.py        browser-use history -> scripts.json (committed, so both steps are optional)
pilot/drive.js          replay driver and sampler, runs in the browser container
pilot/{qualify,full,analyze}.py
replay/                 full-scale replay and write interception (own README)
profile/                CPU and memory by process, thread and module (own README)
intercept/              write interception on WebReplayBench (own README)
results/                mac-partial (stopped run, old driver), amd-28 (pilot), amd-full (replay/), webreplaybench (intercept/)
```

`scripts.json`, `selected.json` and `compiled.json` derive from WebArena-Infinity (MIT, © 2025 web-arena-x). The names and email addresses in them are the benchmark's fictional data.
