# Full-scale replay of WebArena-Infinity

Replays every downloadable successful trajectory (Gemini, Qwen, Kimi) in headless Chromium, checks the result with the official verifiers, holds write requests, and compares 1 core with 2.
Run on 2026-12-30/31 on the AMD laptop (Ryzen 7 7445HS, `performance` governor, otherwise idle). Raw data: [`../results/amd-full/`](../results/amd-full).

## Results

**Replay.** The manifest has 2,329 trajectories of 1,124 tasks; 134 are missing from the dataset (404).

| | Trajectories | Tasks |
| --- | ---: | ---: |
| Downloaded | 2,195 | 1,086 |
| Pass the verifier, first pass | 1,900 (87 %) | 998 |
| Pass after the second chance | **1,995 (91 %)** | **1,026 (94 %)** |

First-pass rate by difficulty: easy 97 %, medium 89 %, hard 80 %. The second chance skips targets that no longer exist (median 1 skipped action, at most 64 % of a script).

**1 core vs 2 cores.** One trajectory per task, 4 repeats, 8,208 runs one at a time, 7,884 valid; 984 tasks have valid pairs.

| | 1 core | 2 cores | Ratio (95 % CI) | A/A, should be 1.0 |
| --- | ---: | ---: | --- | --- |
| Browser launch | 794 ms | 401 ms | 1.96 (1.96–1.97) | 1.004 |
| Task actions | 733 ms | 580 ms | 1.26 (1.25–1.27) | 0.998 |
| Launch + task | | | 1.55 (1.53–1.57) | 1.001 |

- The actions ratio holds in every app (1.15–1.37), difficulty (1.24–1.28) and model (1.20–1.35), and without the second-chance scripts (1.26).
- **It understates the compute gap.** The driver waits two animation frames per step (33 ms). That fixed wait is about half of the 2-core action time.
- **The absolute cost is small:** about 17 ms per step on one core. The original agents took a median of 9.2 s per step.
- **Memory:** peak 300 MB (266–428), of which the Node test driver is about a third (see [`../profile/`](../profile)). Mean/peak is 0.96 during the actions and 0.81 including launch; it does not drop after 2 s idle, but does after 30 s.

**Holding writes** (all 1,995 passing scripts). 1,993 ran to the end with every write held, the server state never changed meanwhile, and 1,991 passed the verifier after release. 981 of 4,984 `PUT`s (20 %) changed nothing.
This is an easy case: the apps keep their state in the page, send it with one kind of request (`PUT /api/state`) and never wait for the answer. For hard cases see [`../intercept/`](../intercept).

## Limits

- 42 of the 1,026 tasks never gave a valid timed pair (28 of them `paypal-my-wallet`) and are excluded. They pass with 300 ms pauses between steps and fail without, mostly because a button does not appear within 4 s. The cause was not investigated.
- Only trajectories that succeeded in the original run exist, so failures and long explorations are missing.
- The apps are small. Live sites use far more memory.
- "1 core" is unmodified, multi-process Chromium pinned to one CPU, not a single-threaded engine.
- Node, the driver, is part of the measurement (34–38 % of the CPU time).

## Two things that broke replays silently

- **Fonts.** Without internet the icon fonts are missing, so icon names appear as text and rows get taller. The recording machines also used Noto Sans. Pixel clicks then hit the wrong element: 67 % of the 205 tested Qwen/Kimi scripts passed before the fix, 95 % after. `fonts.py` makes an offline copy. The earlier 28-task runs (`mac-partial`, `amd-28`) were rendered without these fonts.
- **Date.** The apps read the clock, so the page's `Date` starts at the time each trajectory was recorded.

## Run

Needs Docker with cgroup v2 and `../pilot/setup.sh` done once.

```sh
python3 fetch.py && python3 convert.py && python3 fonts.py
ONE_CPU=3 TWO_CPUS=3,4 SERVER_CPU=1 ./all.sh     # about 10 h; every step resumes
python3 analyze_batch.py; python3 analyze_measure.py; python3 analyze_detail.py
```

`TWO_CPUS` must be two physical cores (`lscpu -e`). `all.sh` starts the timed runs only after the batches are finished.
