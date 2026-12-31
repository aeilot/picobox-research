import csv, sys, statistics as st
for f in sys.argv[1:]:
    rows = list(csv.DictReader(open(f)))
    print(f, f"n={len(rows)}")
    for k in rows[0]:
        if k == "i": continue
        xs = sorted(float(r[k]) for r in rows if r[k] not in ("", "null"))
        if not xs: continue
        p = lambda q: xs[min(len(xs)-1, int(q*len(xs)))]
        print(f"  {k:10s} median={st.median(xs):9.0f}  p10={p(.1):9.0f}  p90={p(.9):9.0f}  min={xs[0]:9.0f}")
