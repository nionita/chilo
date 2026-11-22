---
name: chilo-windows-gui-engine
description: Build and validate a Windows AVX2 Chilo engine for UCI GUIs, using either the verified embedded net or a matching sidecar for a named variant. Use for Windows GUI delivery.
---

# Chilo Windows GUI engine

Confirm the source revision, requested identity, effective search profile and
network. Inspect the selected source and check its UCI options with the
matching Linux build when available.

- For an ordinary build with the requested embedded net, use the Windows AVX2
  target and verify the generated NNUE manifest. Deliver the executable. A
  same-basename sidecar in the GUI directory overrides the embedded net.
- For a named futility variant, build the requested compile-time tuple in
  isolation using `scripts/build_futility_variants.py` and the Windows AVX2
  target. Keep any requested runtime NNUE beside the executable with the
  exact same basename. Record the resolved tuple and net identity.
- When the build advertises UCI `Hash`, set the requested size through the
  GUI in MiB. For a historical build without that option, a requested fixed
  hash size belongs in the isolated build and its receipt.
- Enable tablebases by setting UCI `SyzygyPath` to the GUI host's table
  directory. Use the advertised `SyzygyProbeLimit` for the requested coverage.
  Check the selected binary and available local files. The workstation's
  Linux path is machine-local.

Use a distinct filename such as `chilo-<version>-<identity>-avx2.exe` and
keep existing artifacts unless the operator approves replacement. Record
the Git revision, target, effective options, embedded or sidecar network,
and hashes of delivered files in a build receipt. Confirm the Windows PE
format and report Windows GUI execution separately when it was performed.
