"""Refit the December D1/D2 experiments. Argument is the main checkout's build directory."""
import csv
import hashlib
import json
from pathlib import Path
import sys

import chess.engine
import numpy as np


def quality(row, move, judge):
    s = row["scores"][move][judge]
    if s["cp"] is None:
        return 100.0 * (s["mate"] > 0)
    return 100 * chess.engine.Cp(s["cp"]).wdl(model="sf16", ply=row["ply"]).expectation()


def features(row, margins, judge):
    def gain(u, v):
        return 0.0 if u == v else quality(row, v, judge) - quality(row, u, judge)

    ref = {int(d): t[1] for d, t in row["ref"].items()}
    result = [gain(ref[d], ref[d+1]) if d+1 in ref else np.nan for d in range(8, 12)]
    assert set(row["fixed"]) == {"200000", "500000", "1000000"}
    for m in margins:
        values = []
        for b in row["fixed"].values():
            a, _, u, _ = b["base"]
            c, _, v, _ = b[str(m)]
            cost = gain(v, ref[c]) if c in ref else np.nan
            values.append([c-a, cost, max(cost, 0), gain(u, v)])
        # Require all three budgets for a root's cost, retain every direct comparison.
        result.extend(np.mean(values, axis=0))
    return result


def samples(folder, stage, margins, judge):
    n = 2000 if stage == "development" else 1200
    source = "roots.json" if stage == "development" else "validation.json"
    contract = hashlib.sha256((folder / "receipt.json").read_bytes()).hexdigest()
    roots = json.loads((folder / source).read_text())["roots"]
    assert len(roots) == n
    data = []
    for i, root in enumerate(roots):
        r = json.loads((folder / stage / f"{i:05}.json").read_text())
        assert r["contract"] == contract and r["id"] == root["id"]
        data.append(features(r, margins, judge))
    x = np.array(data)
    rng = np.random.default_rng(20261219 + int(stage == "validation"))
    w = np.vstack([np.ones(n), rng.multinomial(n, [1/n]*n, 3000)])
    y = (w @ np.nan_to_num(x)) / (w @ np.isfinite(x).astype(float))
    return (y[:, :4], *y[:, 4:].reshape(len(y), -1, 4).transpose(2, 0, 1))


def fit(y, margins, grid, family):
    # Profile out the nonnegative amplitude for each candidate decay scale.
    rates = np.geomspace(1/3000, 1/5, 400)

    def basis(m):
        z = rates[:, None] * m
        return np.exp(-z) if family == "exp" else 1/(1+z)

    f = basis(margins)
    norm = (f*f).sum(axis=1)
    projection = np.maximum(0, y @ f.T)
    idx = np.argmax(projection**2 / norm, axis=1)
    amplitude = projection[np.arange(len(y)), idx] / norm[idx]
    return amplitude[:, None] * basis(grid)[idx], amplitude[0], 1/rates[idx[0]]


def rmse(pred, obs):
    return np.sqrt(np.mean((pred-obs)**2, axis=1))


def interval(x):
    return np.round(np.percentile(x[1:], [2.5, 97.5]), 5)


def compare(folder, margins, judge):
    train = samples(folder, "development", margins, judge)
    valid = samples(folder, "validation", margins, judge)
    grid = np.arange(margins[0], margins[-1]+1)
    for name, a, b in zip(("ply", "depth", "signed", "downside", "net"), train, valid):
        print(name, a[0].round(5), b[0].round(5))
    # Depth prediction using aggregate node counts from the earlier sweep.
    sweep, shallow = (("futility-depth1-extended-20261218", "off9") if margins[0] == 0
                      else ("futility-depth2-20261219", "d1depth9"))
    with (folder.parent / sweep / "development.csv").open() as f:
        ratios = {r["trial"]: 1 - float(r["saved_pct"])/100 for r in csv.DictReader(f)}
    implied = np.log([ratios[str(m)] for m in margins])/np.log(ratios[shallow])
    print("depth from node ratios", implied.round(5), "RMSE", rmse(implied, valid[1])[0])
    fits = {}
    for i, label in enumerate(["ply", "depth", "signed", "downside"]):
        errors = []
        families = ("linear", "log") if i == 0 else ("inv", "exp")
        for family in families:
            if i == 0:
                x = np.ones(4) if family == "linear" else np.log(np.arange(9, 13)/np.arange(8, 12))
                coef = (train[0] @ x) / (x @ x)
                pred, a, scale = coef[:, None]*x, coef[0], 0
            else:
                curve, a, scale = fit(train[i], margins, grid, family)
                fits[label, family] = curve
                pred = curve[:, margins-grid[0]]
            err = rmse(pred, valid[i])
            print(label, family, "parameters %.6f %.3f RMSE %.6f" % (a, scale, err[0]))
            errors.append(err)
        print("RMSE first minus second 95%", interval(errors[0]-errors[1]))
    for loss in ("downside", "signed"):
        for family in ("inv", "exp"):
            utility = fits["depth", family]*train[0].mean(axis=1)[:, None] - fits[loss, "exp"]
            peak = utility.max(axis=1)
            best = grid[utility.argmax(axis=1)]
            enabled = best[1:][peak[1:] > 0]
            print(loss, family, "peak", best[0], round(peak[0], 6),
                  "off fraction", round(np.mean(peak[1:] <= 0), 4),
                  "conditional 95%", np.percentile(enabled, [2.5, 97.5]) if len(enabled) else None,
                  "tested", utility[0, margins-grid[0]].round(5))
    for k, m in enumerate(margins):
        print("validation net", m, interval(valid[4][:, k]))


if __name__ == "__main__":
    for j in (1, 0):
        for run, ms in [("futility-d1-depth-benefit-20261219", [0,100,150,200,250,300,500]),
                        ("futility-depth-benefit-20261219", [51,250,400])]:
            print(run, "judge", (200000, 1000000)[j])
            compare(Path(sys.argv[1]) / run, np.array(ms), j)
