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
The last recorded cloud interim was 2,892 games at 120k nodes per move,
−1.32 ± 7.15 Elo and LLR −0.58. The run used normalized SPRT [0,5], with
alpha and beta 0.05, and a 15,000-pair cap. Its frozen package uses
`lmr_pv_policy=exclude` on both sides. No terminal result has been verified.
The adopted QS policy remains `all`.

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
