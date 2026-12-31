# Chromium in Picobox: first measurements

Measured 2026-12-30 on the AMD laptop described in the [main README](../../README.md). Scripts: [`bench/browser/`](../../bench/browser).
All pages except those in `char_quiet.json` are small synthetic local pages, so treat the sizes as lower bounds.

| File | Question | Result |
| --- | --- | --- |
| `branch.json` | Can a running Chromium be branched? | Yes. Median branch 2.7 ms (n=20). DOM, JS heap and the in-environment web server were isolated between two branches and the parent. |
| `char_dirty.json` | What does one step un-share per branch? (8 branches) | Idle 4 MiB, eval 4 MiB, typing 13 MiB, screenshot 13 MiB, page reload 50 MiB, **accessibility snapshot 58 MiB** |
| `char_memory.json` | Does sharing one renderer save memory? (host Chromium, PSS) | 10 pages: 780 MiB with one renderer each, 659 MiB with one shared renderer (−15 %). A page that spins for 500 ms then blocks its neighbours for about 450 ms. |
| `char_quiet.json` | When does a live page have no request in flight? (20 s) | See below |

Memory per branch is the change in the host's `MemAvailable` divided by the number of branches, so it includes noise from the rest of the system.

**Live pages.** 6 of 8 sites are usable. **Ignore CNN** (one request, empty title) **and Fidelity** (HTTP/2 error): neither page loaded, so their "quiet" values mean nothing.

- Wikipedia, Hacker News, GitHub and Weather Underground were quiet 87–96 % of the time, first after 0.7–2.3 s.
- BBC News was never quiet for 500 ms.
- Vanguard was never quiet because of one hanging logging request; ignoring requests longer than 5 s, it was first quiet after 8.0 s.

Each site was loaded once.
