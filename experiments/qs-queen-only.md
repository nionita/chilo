# Queen-only QS promotions

The optional `qs_promotion_policy=queen_only` omits rook, bishop and knight
promotions during QS generation, including check evasions. The default `all`
and normal-search promotion generation are unchanged. UCI selects this with
`setoption name QSPromotions value queen_only`; changing it clears search caches.
The `q_underpromotions_omitted` diagnostic counts three omissions per legal
promotion destination at visited QS nodes.

Candidate: `experiments/profiles/exp-qs-queen-only.json`.
Control: `experiments/profiles/search-01-logquiet.json`.
Both use the same committed engine framework and all other settings.
This pairing is the original screen contract. A fresh test on
`search-02-pv-before` should enable PV-before on both sides and vary only QS
promotion policy.

Validated: state-validation engine suite (including promotion fixtures and perft),
19 profile tests, and 22 selfplay configuration/recovery tests.

## Cloud closeout — 2026-11-20

The fixed-node screen finished at its **15,000-pair cap, inconclusive**.
Queen-only scored **50.195%**, or **+1.36 ± 2.23 Elo** and
**+2.39 ± 3.93 normalized Elo** (95% error). The 30,000 games yielded
9,766 wins, 10,585 draws and 9,649 losses. The pentanomial bins were
`[626,2255,9133,2348,638]`. Final LLR was **−0.139** within ±2.944 on
normalized SPRT [0,5], alpha and beta 0.05.

Both players used 120k nodes per move, the same g4t4 weights, a common
executable from `123614c`, and `lmr_pv_policy=exclude`. Mean completed depth
was 9.843 for queen-only and 9.831 for all promotions, with median 9 on
both sides. The evidence supports retaining `all` as the adopted policy.
Strength on the current PV-before profile and at timed controls remains
unmeasured.

The result bundle matched the cloud SHA-256
`25cc49ede5cc4b4c6c5f8eeb1fd50ccbb6c1674c18228ab778405cabcea60809`
and is retained at
`~/Tune/futility/qs-queen-only-results-20261120T101408Z.tgz`.
The frozen package identity, effective match contract, opening order,
terminal counters and score were checked. The bundle contains a
[final result](evidence/qs-queen-only-20261120/results.json) and
[diagnostics](evidence/qs-queen-only-20261120/diagnostics-summary.json).
The full game journal remains on the cloud.

## Historical screen preparation

Preparation (does not start games):

```sh
python3 scripts/prepare_search_match.py \
  --candidate experiments/profiles/exp-qs-queen-only.json \
  --control experiments/profiles/search-01-logquiet.json \
  --preset cloud-fixed-nodes \
  --weights ~/Tune/nmp/artifacts/chilo-g4t4-64x8.bin \
  --book ~/Tune/open-moves/open-moves-unique.fen \
  --opening-seed 20261117 --output /tmp/qs-cloud-review --dry-run
```

Defaults: 120k nodes/move, one worker, 15,000 pairs, normalized SPRT [0,5],
alpha/beta .05, existing adjudication. Remove dry-run and use a fresh output
path to materialize. Then use its launch.py verify, dry-run, start or resume.
Start requires separate operator authorization. A cap without a boundary is
inconclusive. This screen does not establish timed strength.

Preparation is machine-local. Before cloud execution, prepare on destination
or qualify a relocatable package; verify server availability, frozen hashes,
and absence of duplicate runners. Preserve historical runners and journals:
adding the effective QS field changes newly generated contracts, and old runs
must recover using their exact frozen executable/launcher.
