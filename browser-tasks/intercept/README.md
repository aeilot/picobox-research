# Can writes be recognised before they are sent?

Tests request interception on [WebReplayBench](https://github.com/mahirlabibdihan/WebReplayBench) (commit `3f0dbc4`), a shop that reports for every response whether the database really changed.
It has `GET`s that write and `POST`s that only read. Run on 2026-12-30: 105 scenarios, no errors, and every database change agrees with the benchmark's label. Data: [`../results/webreplaybench/`](../results/webreplaybench).

| Rule, applied before sending | Writes caught | Reads held needlessly |
| --- | ---: | ---: |
| HTTP method only | 35 of 50 (70 %) | 14 of 104 (13 %) |
| Method, or a write verb in the URL path | 47 of 50 (94 %) | 14 of 104 (13 %) |

- **Holding works when the rule is right.** The database did not change while a write was held, and after release it was identical to a normal run (35 of 35 and 47 of 47).
- **Some writes look exactly like reads.** Opening a message marks it read; opening a product records a view.
- **A branch usually cannot continue past a held request.** With the method rule, 2 of 49 pages already showed the final result; the others needed the answer.

**Limits.** The benchmark collects hard cases on purpose, so these are not rates for real sites. The verb list was written after reading its README, so 94 % is optimistic. Each scenario ran once per rule.

`run.py` has the setup commands; `analyze.py` prints the table from `out/`.
