"""Offline secondary analysis. Run from the repository root, e.g. python -B audit_tables.py tmp.
The optional argument is a NEW output directory. Existing files are never replaced.
"""
from pathlib import Path
import csv
import sys
import numpy as np
from simulate import generate, make_queries, scenarios

ROOT = Path(__file__).resolve().parent
MODES = ("scattered20", "cluster20", "scattered50", "outage_M100",
         "outage_H100", "outage_F100", "outage_D100", "outage_FD100")
if not __debug__:
    raise RuntimeError("Assertions must be enabled.")


def read(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_access(options, enabled, queries):
    """Explicit graph traversal using Python sets, separate from the bitset and SQL code."""
    memberships, hierarchy, folder, doc = options
    m, h, f, d = enabled
    parents = [set(row[flag]) for row, flag in zip(hierarchy, h, strict=True)]
    result = []
    for u, t in queries:
        seen = set(memberships[u][m[u]])
        fringe = list(seen)
        while fringe:
            child = fringe.pop()
            if child < len(parents):
                unseen = parents[child] - seen
                fringe.extend(unseen)
                seen.update(unseen)
        grants = set(doc[t][d[t]]) | set(folder[t // 10][f[t // 10]])
        result.append(bool(seen & grants))
    return np.array(result)


def classify():
    pairs = read("results/pairs.csv")
    assert len(pairs) == 20000
    archived = {(int(r["seed"]), r["sample"], r["mode"] + r["rate"]): r
                for r in read("simulation/results/cells.csv")
                if r["employees"] == "10000" and r["levels"] == "5"}
    rows = []
    for seed in range(40):
        series = "A" if seed < 20 else "B"
        options, state, random_order, block_order = generate(2, 5, seed)
        q = make_queries(2, 5, seed, options)
        full = read_access(options, state, q)
        assert read_access(options, [np.ones_like(x) for x in state], q[500:]).all()
        sample = pairs[500 * seed:500 * (seed + 1)]
        for i, r in enumerate(sample, 500):
            assert (int(r["seed"]), int(r["index"]), int(r["user"]), int(r["document"]),
                    int(r["truth"])) == (seed, i, *q[i], int(full[i]))
        for pattern, rate, mask in scenarios(state, random_order, block_order):
            mode = pattern + str(rate)
            if mode not in MODES:
                continue
            budgets = tuple(int(x.sum()) for x in mask)
            if mode in ("scattered20", "cluster20"):
                assert budgets == (4000, 160, 2000, 20000)
            elif mode == "scattered50":
                assert budgets == (10000, 400, 5000, 50000)
            elif mode == "outage_M100":
                assert budgets == (20000, 0, 0, 0)
            low = read_access(options, [x & ~m for x, m in zip(state, mask)], q)
            high = read_access(options, [x | m for x, m in zip(state, mask)], q)
            assert np.all(low <= full) and np.all(full <= high)
            if mode in MODES[:3]:
                labels = np.where(low, "1", np.where(high, "?", "0"))
                assert [x[mode] for x in sample] == labels[500:].tolist()
            for name, s in (("uniform", slice(0, 500)), ("route", slice(500, 1000))):
                a = int(full[s].sum())
                r = int(low[s].sum())
                v = int((~high[s]).sum())
                row = dict(series=series, seed=seed, sample=name, mode=mode, N=500, allowed=a,
                           denied=500-a, retained=r, revoked=v, unknown=500-r-v,
                           false_if_zero=a-r, unknown_denials=500-a-v)
                if seed < 20:
                    old = archived[seed, name, mode]
                    assert all(row[k] == int(old[k]) for k in list(row)[4:])
                rows.append(row)
    return rows


def rates(x):
    a, d, r, v = x.T.astype(float)
    assert (a > 0).all() and (d > 0).all()
    return 100 * np.column_stack(((r+v)/(a+d), r/a, v/d, v/d-r/a))


def summarize(rows):
    # Sample entire graphs with replacement. Reuse the draw for all scenarios within a series.
    rng = np.random.default_rng(20261217)
    totals, intervals = [], []
    for group in ("A", "B"):
        seeds = rng.integers(0, 20, (10000, 20))
        for name in ("route", "uniform"):
            point, draws = {}, {}
            for m in MODES:
                rs = sorted((r for r in rows if (r["series"], r["sample"], r["mode"]) ==
                             (group, name, m)), key=lambda x: x["seed"])
                assert len({r["seed"] for r in rs}) == len(rs) == 20
                y = np.array([[r[k] for k in ("allowed","denied","retained","revoked")] for r in rs])
                point[m] = rates(y.sum(axis=0, keepdims=True))[0]
                draws[m] = rates(y[seeds].sum(axis=1))
                totals.append(dict(series=group, sample=name, mode=m,
                                   **{k: sum(r[k] for r in rs) for k in list(rs[0])[4:]},
                                   **{k: f"{v:.4f}" for k, v in zip(
                                       ("coverage_pct","retention_pct","denial_pct","gap_pp"), point[m])}))
            for m in ("cluster20","outage_M100"):
                key = m + "_minus_scattered20"
                point[key] = point[m] - point["scattered20"]
                draws[key] = draws[m] - draws["scattered20"]
            for m in point:
                low, high = np.quantile(draws[m], [.025, .975], axis=0, method="linear")
                for j, metric in enumerate(("coverage","retention","denial","gap")):
                    intervals.append(dict(series=group, sample=name, scenario=m, metric=metric,
                                          estimate=f"{point[m][j]:.4f}", p025=f"{low[j]:.4f}",
                                          p975=f"{high[j]:.4f}"))
    return totals, intervals


def main():
    if len(sys.argv) > 2:
        raise SystemExit("Pass a new directory name or omit it to print the summary.")
    rows = classify()
    totals, intervals = summarize(rows)
    for r in totals:
        if r["sample"] == "route":
            print(*r.values())
    if len(sys.argv) == 2:
        out = Path(sys.argv[1])
        out.mkdir(parents=True, exist_ok=False)
        write(out / "by_graph.csv", rows)
        write(out / "summary.csv", totals)
        write(out / "graph_bootstrap.csv", intervals)


if __name__ == "__main__":
    main()
