"""Measure P(final score > alpha | gap band, remaining depth) on FP-off visits."""
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def main(source, out):
    out.mkdir(exist_ok=True)
    records = sorted(map(json.loads, (source / "results.jsonl").read_text().splitlines()),
                     key=lambda r: r["root"])
    assert len(records) == len({r["root"] for r in records}) == 100
    ids, counts = [], []
    total = excluded = negative = 0
    # Keep one-unit finite histograms up to 1000, plus an inclusive overflow bin.
    for r in records:
        raw = (source / (r["root"] + ".bin")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == r["sha256"]
        if r["baseline"]["depth"] != 10:
            continue
        ids.append(r["root"])
        a = np.frombuffer(raw, dtype="<i4,<i4,u1,u1,u1,u1")
        assert len(a) == r["visits"] and not any(r["baseline"]["cuts"])
        x, d, raised, finite = (a[k] for k in ("f0", "f2", "f4", "f5"))
        assert ((d >= 1) & (d <= 5) & (raised <= 1) & (finite <= 1)).all()
        total += len(a)
        excluded += int((finite == 0).sum())
        negative += int(((finite == 1) & (x < 0)).sum())
        for depth in range(1, 6):
            assert ((d == depth) & (finite == 1)).sum() == r["expected"].get(str(depth), 0)
        index = (d.astype(int)-1)*1001 + np.minimum(x, 1000)
        def histogram(mask):
            return np.bincount(index[mask], minlength=5005).reshape(5, 1001)
        counts.append([[histogram(mask), histogram(mask & (raised == 1))]
                       for mask in [x >= 0, (x >= 0) & (finite == 1)]])
    h = np.array(counts)
    print("roots, visits, mate windows, finite negative, finite eligible",
          len(ids), total, excluded, negative, h[:, 1, 0].sum())
    assert len(ids) == 94 and h[:, 1, 0].sum() == total - excluded - negative
    for filename, window in [("curves.csv", 0), ("finite.csv", 1)]:
        cum = h[:, window].sum(axis=0)[:, :, ::-1].cumsum(axis=2)[:, :, ::-1]
        with (source / filename).open() as f:
            for row in csv.DictReader(f):
                d, m = int(row["depth"]), int(row["margin"])
                if m <= 1000:
                    assert tuple(cum[:, d-1, m]) == (int(row["cuts"]), int(row["raises"]))
    np.savez_compressed(out / "counts.npz", roots=ids, visits=h[:, 1, 0], raises=h[:, 1, 1])
    w = np.random.default_rng(20261220).multinomial(len(ids), [1/len(ids)]*len(ids), 5000)
    with (out / "conditional.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow("windows width depth low high visits raises roots roots_raising percent lower95 upper95".split())
        for j, name in [(1, "finite"), (0, "all")]:
            for width in (25, 100):
                starts = np.arange(0, 1001, width)
                bins = np.add.reduceat(h[:, j], starts, axis=-1)
                for d in range(5):
                    visits, events = bins[:, :, d].transpose(1, 0, 2)
                    den, num = w @ visits.astype(float), w @ events.astype(float)
                    rates = np.divide(100*num, den, out=np.full_like(num, np.nan), where=den > 0)
                    for i, lo in enumerate(starts):
                        n, k = visits[:, i].sum(), events[:, i].sum()
                        # A zero-event empirical bootstrap gives no usable upper bound.
                        ci = np.nanpercentile(rates[:, i], [2.5, 97.5]) if 0 < k < n else ["", ""]
                        writer.writerow([name, width, d+1, lo, lo+width-1 if lo < 1000 else "",
                                         n, k, np.count_nonzero(visits[:, i]), np.count_nonzero(events[:, i]),
                                         100*k/n if n else "", *ci])


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
