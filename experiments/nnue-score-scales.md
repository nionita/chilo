# Independent NNUE training score scales

The existing NNUE objective uses `--score-scale` for both the teacher score
and the raw prediction before applying `tanh`. The two sides can now use
independent scales. Defaults reproduce the historical 600/600 loss.

- `--target-score-scale` changes the teacher-score transform.
- `--prediction-score-scale` changes the prediction transform and thus the
  raw score that corresponds to a given transformed target.
- `--score-scale` remains the fallback for either omitted override. All
  supplied scales must be finite and positive.
- The checkpoint's training record and the training manifest always record
  both resolved scales. The legacy `score_scale` field is present when they
  agree. Continue an asymmetric recipe by passing both flags again when
  reloading a checkpoint. The flags are separate from the export and QAT
  quantization scale `--output-scale`.

Both `scripts/train_nnue.py` and `scripts/run_nnue_workflow.py` accept the
overrides. The initial G4 comparison uses target/prediction pairs 600/600,
900/600, and 600/900. Use the same frozen training and validation rows,
initialization, training budget, 64×8 architecture, result weight, and export
settings. Use a held-out score or move-ordering criterion shared by all runs
to compare the models.

## Qualification before the GPU handoff

The local smoke test uses a small slice of the archived G4 rows. Prepare it
once and train each recipe for one CPU epoch with the same seed. Check the
resolved scales in the checkpoints and manifests, use the same export settings,
and verify the exported binaries can evaluate FENs in Chilo. Qualify the
`--score-scale` fallback alongside the asymmetric recipes before the full
G4 runs on the GPU machine.
