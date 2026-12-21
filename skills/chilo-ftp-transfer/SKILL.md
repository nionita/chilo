---
name: chilo-ftp-transfer
description: Prepare and hand off Chilo cloud server tests, including overnight runs, restart instructions, FTP delivery and result collection. Also use for Chilo file transfers through the shared FTP/WebDAV staging folder.
---

# Chilo FTP transfer

Use this skill when moving experiment packages or results through the shared transfer folder. The FTP endpoint is `10.0.0.6`, account `ftp`, remote directory `/PUBLIC/transf` (also exposed to the operator as a WebDAV drive). Use `scripts/ftp_transfer.py` to list, upload, or download files.

## Cloud test workflow

These rules apply to the operator's Chilo cloud server. For a request to
start a cloud test, prepare the package locally, upload and verify it on
FTP, then give the operator the commands to run. The assistant has no
direct access to the server. Skip SSH, hostname and credential checks.
The operator copies the files, launches, monitors and collects the run.
Report it as ready until the operator confirms launch.

- Use **one CPU core total**. Serialize games, searches and workers. Set
  engine threads and any numerical library thread pools to one. Avoid
  concurrent jobs on the server. Size overnight runs from measured cloud
  throughput when available.
- Use explicit **node budgets only**. Specify nodes per move for games or
  per search for probes. Keep timed tests and fixed-depth-only searches
  local. Depth may be recorded or used as a safety ceiling. Report
  ceiling hits separately. Elapsed time is useful for ETA only.
- For long runs require durable checkpoints, a single-run lock, and
  an explicit resume path. Persist completed work atomically. Verify
  frozen inputs, settings and saved records before continuing. Preserve
  ordering, seeds and paired-game state. Replay only unfinished work.
  Smoke-test stop and resume locally before upload. A detached process
  alone does not provide recovery. Log progress and ETA periodically.
- Stage a Linux .tgz and SHA-256 sidecar locally. Include the runner,
  manifest and required inputs or verify reusable server files by hash.
  State any required prior directories. Follow the transfer checks below.
- Give copyable commands using the **actual packaged interface**. Include
  the FTP names, checksum verification in /tmp, safe extraction into a
  fresh permanent /home/ubuntu directory, preflight and a disconnect-safe
  start with nohup, append logging, stdin redirected from /dev/null and
  background execution. Include tail -f with the exact log path.
- Provide separate pause and resume instructions. Check the existing
  runner and lock first. Resume in the same directory without extracting
  again. Explain how to clear a stop marker if the runner uses one.
- Include the completion check, collection command, exact /tmp result
  archive path and sha256sum command. Ask the operator to copy the
  archive to /PUBLIC/transf and report the digest. Retrieve it locally,
  verify the digest and check completeness against the frozen manifest.

## Minimal payload first

- Match the payload to the task before requesting or creating an archive.
  Candidate/result analysis normally needs reports, state, config/receipts,
  manifests and a lightweight runner log, not game journals or full stores.
  BO bootstrap needs a compact verified observation export. Reuse existing
  artifacts by hash; transfer missing raw evidence only for an actual archival,
  recovery or raw-recalculation need. Do not automatically collect full evidence
  just because a remote run finished. Leave originals in place.
- Once trusted source verification exists, transfer integrity is a byte/hash
  comparison, not another game-by-game audit. Do not trigger repeated expensive
  result revalidation on the source, staging server and destination. State when
  only a summary was received; do not label it a complete evidence backup.

## Security and routing

- The helper first reads `~/.config/chilo/ftp.netrc`, a dedicated, untracked
  local credential file. On POSIX it requires a regular file owned by the current
  user with exact mode `0600`; unsafe or malformed existing files fail closed.
  An absent file falls back to the hidden password prompt. A machine-specific
  `machine 10.0.0.6` entry with `login ftp` is required; default netrc entries are
  not used. `--credentials-file PATH` before the subcommand selects another file.
- The user can create this plaintext, permission-protected file with
  `python3 skills/chilo-ftp-transfer/scripts/ftp_transfer.py configure`.
  Configuration uses a hidden prompt, performs no FTP connection, and refuses
  to replace an existing file unless `configure --overwrite` is explicit.
  Keep the password inside that private credential file and helper process;
  never put it in this skill, memory, repo files, command arguments or logs.
  Do not read/display the credential file to obtain its value in model context.
  No password guessing or blank-password retries when credentials are absent;
  use the hidden prompt or let the user configure the file locally.
- This is plain FTP, so credentials and file contents are not encrypted on the network. Use it only on the expected trusted LAN; do not use it over an untrusted network.
- `10.0.0.6` is a private LAN address. Do not assume the cloud server can reach it. The normal route is workstation ↔ FTP/WebDAV staging folder ↔ cloud server, using the operator's mapped WebDAV drive and SSH/SCP as appropriate. The operator handles the cloud hop.
- On the cloud, stage incoming and outgoing tar archives under `/tmp`. Extract run packages into a permanent directory under `/home/ubuntu`, not into `/tmp`; running jobs and evidence must survive temporary-file cleanup. Report cloud commands with `/tmp/archive.tgz` as the archive path, rather than assuming the archive was copied into the home or package directory.
- This helper does not delete remote files. It refuses to overwrite either a remote or local file unless `--overwrite` is explicitly supplied.

## Commands

One-time credential setup, from the repository root (the password is hidden):

```sh
python3 skills/chilo-ftp-transfer/scripts/ftp_transfer.py configure
```

Normal transfers then read the credential internally:

```sh
python3 skills/chilo-ftp-transfer/scripts/ftp_transfer.py list
python3 skills/chilo-ftp-transfer/scripts/ftp_transfer.py put /path/to/archive.tgz
python3 skills/chilo-ftp-transfer/scripts/ftp_transfer.py get archive-results.tgz --output /path/to/archive-results.tgz
```

`put` uses the local basename as the remote filename; `--remote-name NAME` changes it. `get` defaults to writing into the current directory; `--output PATH` selects another destination. For an intentional replacement, add `--overwrite` to `put` or `get`. The helper prints the byte count and SHA-256 after transfer and checks the server-reported size when available.

## Integrity checks

- The SHA-256 printed by `put` is the **local source** hash, not proof of the remote file's content. Compare with a trustworthy received-file hash; if unavailable, download back once with `get` and compare SHA-256 or bytes. Once equality is established, do not repeat the round trip or semantic validation. `gzip -t` checks format, not source equality, and need not be repeated at every hop after identical bytes are verified.
- Preserve the known-good source SHA-256 across the Windows/WebDAV and SCP hops. On the cloud, use `sha256sum /tmp/archive.tgz` and `gzip -t /tmp/archive.tgz` before extracting. On Windows, use `Get-FileHash -Algorithm SHA256` on both the received local file and the mapped WebDAV copy. Ask for the source hash when receiving results if it was not supplied; without one, report that end-to-end source equality has not been verified.
- A prior result transfer had different source and WebDAV hashes even though a file with the expected name was present. A fresh filename for a newly recopied, known-good archive resolved that case. On a mismatch, do not extract/import the archive or relabel its hash as expected. Report the mismatch and request a verified recopy, preferably under a fresh filename; do not silently overwrite files or keep retrying indefinitely.

## Typical round trip

1. On this workstation, use `list` when needed and `put` to upload. Verify received content against the source hash, using one download-back if a trustworthy remote hash is unavailable.
2. On Windows, the same `/PUBLIC/transf` contents are available through the operator's WebDAV drive. Copy the file to or from the cloud server's `/tmp` with the usual SSH/SCP workflow, checking against the source SHA-256. The helper does not automate credentials or remote SSH access.
3. After the cloud task completes, create its result archive under `/tmp`, record its source SHA-256, and copy it to the staging folder. Use `get` here and compare that hash before accepting the results. Transfer only the requested results/evidence, not a broad home directory or runtime environment.
4. Do not remove staged files as part of a transfer. Clean them up only after confirming that the destination copy is complete and verified.
