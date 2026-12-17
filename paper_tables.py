"""Rebuild every data cell of the six manuscript tables from local records."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENUM = ROOT / "enumeration"
if not __debug__:
    raise RuntimeError("Keep assertions enabled.")


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def build():
    tables = {}
    data = rows(ROOT / "validation/summary.csv")
    cases = [("scattered20", "Random 20%"), ("cluster20", "Group 20%"),
             ("scattered50", "Random 50%"), ("outage_M100", "All user links")]
    a = [["Set", "Hidden records", "Coverage", "Retained", "Denied"]]
    for series in ("A", "B"):
        for mode, label in cases:
            r, = [x for x in data if (x["series"], x["sample"], x["mode"]) == (series, "route", mode)]
            n, yes, no, path, cut = (int(r[k]) for k in ("N","allowed","denied","retained","revoked"))
            assert n == yes + no == 10000
            assert int(r["unknown"]) == n - path - cut
            a.append([series, label, f"{100*(path+cut)/n:.2f}%", f"{path:,}/{yes:,}", f"{cut:,}/{no:,}"])
    tables["I"] = a

    b = [["Gaps / hidden groups", "Resolved", "Coverage", "Certified denials"]]
    masks = rows(ENUM / "patterns/results/masks.csv")
    denials = {r["mask"]: r for r in rows(ENUM / "experiments/results/denied.csv") if r["n"] == "4"}
    for g, c, expected in [(2,0,12),(2,1,4),(4,0,6),(4,1,24),(4,2,6)]:
        matched = [x for x in masks if x["n"] == "4" and x["M"] == x["G"]
                   and int(x["hidden"]) == g and int(x["both_missing"]) == c]
        assert len(matched) == expected
        distinct = set()
        for x in matched:
            entry = denials[x["mask"]]
            good = int(x["RETAINED"]) + int(x["REVOKED"])
            total = int(x["observations"])
            assert total == 2**(8-g) and int(entry["denied"]) == 81
            assert int(entry["certified"]) == (0 if c else 2**g * 3**(4-g))
            distinct.add((good, total, int(entry["certified"])))
        (good, total, certified), = distinct
        b.append([f"{g} / {c}",f"{good}/{total}",f"{100*good/total:.2f}%",f"{certified}/81"])
    tables["II"] = b

    c = [["Edge probability", "Coverage (same)", "Coverage (split)", "D (split)"]]
    w = rows(ENUM / "experiments/results/weights.csv")
    for p in ("0.2","0.5","0.8"):
        same = [x for x in w if x["p"] == p and x["same"] == "True"]
        split = [x for x in w if x["p"] == p and x["same"] == "False"]
        assert len(same) == 4 and len(split) == 12
        assert all(float(x["denial_cert_pct"]) == 0 for x in same)
        def pct(group, metric):
            value, = {float(x[metric]) for x in group}
            return f"{value:.2f}%"
        c.append([p, pct(same,"coverage_pct"), pct(split,"coverage_pct"), pct(split,"denial_cert_pct")])
    tables["III"] = c

    small = rows(ENUM / "experiments/results/small.csv")
    def counts(r, keys):
        return [f"{int(r[k]):,}" for k in keys.split()]
    d = [["Groups (views)", "Retained", "Revoked", "Unresolved"]]
    for x in small:
        d.append([f"{x['n']} ({int(x['views']):,})"] + counts(x, "RETAINED REVOKED UNKNOWN"))
    tables["IV"] = d

    outcomes = json.loads((ENUM / "original/results/summary.json").read_text())["4"]["all"]["counts"]
    e = [["Rule", "Supported", "Unsupported", "Deferred"]]
    for name, key in (("Fill gaps with zero","visible"), ("Wait for all facts","all_known"),
                      ("Accept visible path","visible_or_wait"), ("Two bounds","bounds"),
                      ("Path and cut","path_audit")):
        x = outcomes[key]
        bad = x["unsupported_retention"] + x["unsupported_revocation"]
        assert x["justified"] + bad + x["unknown"] == 6561
        e.append([name, f"{x['justified']:,}", f"{bad:,}", f"{x['unknown']:,}"])
    tables["V"] = e

    f = [["Graph", "Retained", "Revoked", "Unresolved"]]
    nested = {r["graph"]:r for r in rows(ENUM / "nested/results/summary.csv")}
    for code, name in (("series","Two stages"), ("gates","Entry and exit"), ("mesh","Two layers"),
                       ("bypass","Shortcuts"), ("cycle","Cycle")):
        x = nested[code]
        assert sum(int(x[k]) for k in ["retained","revoked","unresolved"]) == 6561
        f.append([name] + counts(x, "retained revoked unresolved"))
    tables["VI"] = f
    return tables


if __name__ == "__main__":
    for number, table in build().items():
        print(f"\nTable {number}")
        for row in table:
            print(" | ".join(row))
