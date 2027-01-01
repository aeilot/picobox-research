# Where one browser step spends CPU and memory

Splits every step of a replayed task by process, thread and module. Chromium is unmodified and headless; the scripts come from [`../replay/`](../replay).
Run on 2026-12-31: 39 WebArena-Infinity tasks (13 apps, one task per difficulty), 312 runs, all valid. Data: [`../results/profile-39/`](../results/profile-39). **The run over all 981 tasks has not been done.**

A step has four phases: the **action**, **settle** (two animation frames), the accessibility **snapshot**, and a 300 ms **pause** that catches background work.

## CPU per step (2 cores, ms)

| Process | Action | Settle | Snapshot | Pause | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Page renderer | 8.6 | 6.8 | 9.1 | 3.2 | 27.6 |
| GPU process (software compositing) | 1.0 | 5.0 | 2.5 | 3.7 | 12.2 |
| Browser process | 4.7 | 2.3 | 2.2 | 1.2 | 10.3 |
| Network | 0.5 | 0.2 | 0.3 | 0.3 | 1.3 |
| **Browser, total** | | | | | **51.7** |
| Node test driver | 7.2 | 3.3 | 5.7 | 6.4 | 22.6 |

- Threads that only draw (the GPU process's compositor thread and the page's compositor thread) use about 30 % of the browser's CPU. Traces put all drawing work, including paint and raster, at 48 %; tracing inflates the pause phase, so read this as a third to a half.
- The page's own scripts are about 9 % and style plus layout about 5 % (from traces).
- By app: 31 to 94 ms per step. Idle: 2 to 10 ms per second.
- Launch costs about 780 ms of CPU, a quarter of it for the other renderers (see below).

## Memory after the last step (MiB, private + shared)

Page renderer 48, other renderers 43, browser process 42, GPU process 31, network 19, zygotes 14, storage 5: **browser 202**. The Node driver adds 95.
Program code (another 207 MiB for the browser) is file-backed and shared between sessions.

- **The "other renderers" are not mainly spares.** One is a pre-started spare; the larger one is Chrome's own address-bar popup (`chrome://omnibox-popup.top-chrome`). Full Chrome loads its browser UI even in headless mode. `summary.txt` labels both "renderer (spare)". The headless shell of the same Chromium build has neither.
- The "300 MB peak" in [`../replay/`](../replay) includes the driver, which is about a third of it.
- Memory grows by about 2.6 MiB per step. After 30 s idle it falls from 194 to 160 MiB (measured with huge pages off).

## Memory written per step

This is what a forked branch would have to copy. **Browser: about 52 MiB per step**, a quarter of its memory: page 19, GPU process 12, browser process 9, network 1, shared memory 11. By app: 40 to 74.
An idle browser still writes about 57 MiB in 30 s.

## How it is measured

- **CPU:** a sampler in another container on another CPU reads every thread's `schedstat` at each phase boundary. The sum over threads equals the container's `cpu.stat`.
- **Memory:** `smaps_rollup` per process; the sum of anonymous and shared PSS equals the container's `memory.stat`.
- **Written pages:** soft-dirty bits, cleared at each boundary, with transparent huge pages off (`nothp.c`) so that pages are 4 KiB.
- **Modules:** Chromium traces, self time per slice (`modules.py`). About 10 % is unclassified. Use the shares, not the absolute values.

## Limits

- Small apps, one trajectory per task, one repeat for memory. Real sites are heavier.
- Written pages include newly allocated ones, so 52 MiB is an upper bound for copying after a fork.
- Run-queue wait is reported for one core only; with two, the kernel counter gives impossible values when a thread changes CPU.

## Run

```sh
gcc -static -O1 -o out/nothp nothp.c
./all.sh detailed      # 39 tasks, about 1.4 h
./all.sh               # then all 981 tasks, about 5 h more; resumes
python3 analyze.py     # or: python3 analyze.py runs-all
```

`../run-day.sh` runs everything that is still open, in about 13 h: ten Chromium variants on the 39 tasks (`collect.py variants`, `analyze_variants.py`), all 1,995 scripts under five of them, and the 981-task profile with full Chromium and with the headless shell. The variants are defined in `../replay/drive.js`:

- `nospare` no spare renderer; `fewproc` GPU and network inside the browser process; `single` everything in one process (crashes with full Chromium, so headless shell only).
- `nodraw` makes the root element fully transparent. Chromium then skips raster and drawing but keeps layout, hit testing, animation frames, animation events and IntersectionObserver.
