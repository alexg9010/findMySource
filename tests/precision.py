"""Precision per evidence kind: how often the script fms picks really made the file, on a real project (#39).

    python tests/precision.py sample .fms/manifest.tsv labels.tsv [--per 10] [--seed 1]
    ... open labels.tsv, fill in the `correct` column ...
    python tests/precision.py score .fms/manifest.tsv labels.tsv

sample: per evidence kind, up to --per random outputs that fms linked, with the chosen script(s) and code line.
Check each row against the code and fill in `correct`: y (the script made the file; for a tie, one of them did),
n (it did not), ? (cannot tell). Keep labels.tsv outside the repository: it holds the project's paths.
score: precision per evidence kind with the current manifest, so a rescan after a rule change is scored against
the same labels. A row whose sources changed since it was labelled is listed for checking again, not scored.
"""
import argparse
import csv
import random
import sys
from collections import Counter, defaultdict

COLS = ["evidence", "output", "sources", "evidence_code", "correct", "note"]


def manifest(path):
    csv.field_size_limit(2**31 - 1)
    with open(path) as fh:
        return {r["output"]: r for r in csv.DictReader(fh, delimiter="\t") if r["sources"]}


def kind(r):
    return r["evidence"].split(";")[0]


def sample(rows, per, seed):
    by = defaultdict(list)
    for r in rows.values(): by[kind(r)].append(r)
    rnd = random.Random(seed)
    return [dict(r, correct="", note="") for k in sorted(by) for r in rnd.sample(sorted(by[k], key=lambda r: r["output"]),
                                                                                 min(per, len(by[k])))]


def score(rows, labels):
    """-> ({kind: Counter(y=, n=, ?=)}, [outputs to check again])"""
    res, again = defaultdict(Counter), []
    for lab in labels:
        r = rows.get(lab["output"])
        if r is None or r["sources"] != lab["sources"]: again.append(lab["output"]); continue
        res[kind(r)][(lab["correct"].strip().lower() or "?")[0]] += 1
    return res, again


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["sample", "score"])
    ap.add_argument("manifest")
    ap.add_argument("labels")
    ap.add_argument("--per", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rows = manifest(a.manifest)
    if a.cmd == "sample":
        with open(a.labels, "w", newline="") as fh:
            w = csv.DictWriter(fh, COLS, delimiter="\t", extrasaction="ignore")
            w.writeheader(); w.writerows(sample(rows, a.per, a.seed))
        return print(f"wrote {a.labels}: fill in `correct` (y/n/?), then run score", file=sys.stderr)
    with open(a.labels) as fh:
        res, again = score(rows, list(csv.DictReader(fh, delimiter="\t")))
    print(f"{'evidence':14} {'right':>5} {'wrong':>5} {'?':>3}  precision")
    for k, c in sorted(res.items(), key=lambda kc: -(kc[1]["y"] + kc[1]["n"])):
        n = c["y"] + c["n"]
        print(f"{k:14} {c['y']:5} {c['n']:5} {c['?']:3}  " + (f"{c['y'] / n:.0%}" if n else "-"))
    if again: print(f"\nsources changed since labelling, check again: {len(again)}\n  " + "\n  ".join(again[:20]))


if __name__ == "__main__":
    main()
