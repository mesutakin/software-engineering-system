# Evidence Provenance Verification (SES v1.0.0 release candidate)

## Two independent layers

- **L1 — structural/semantic validation:** `validate_evaluation.py` and `validate_security_report.py` check JSON shape, outcome/evidence semantics, IDs, coverage and required typed fields. L1 success means the report is structurally consistent; it does not prove evidence exists.
- **L2 — local provenance verification:** `verify_evidence.py` checks declared evidence against a trusted local worktree. In this release it supports P0 (declared) and P1 (safe path, file exists, line range and optional content hash match the current worktree). It does not claim commit authenticity.

## Safe verifier contract

The verifier is read-only. It never executes a command stored in a report, makes network requests, or fetches HTTPS URIs. Remote artifact URIs remain metadata and normally produce `unverified`. Unsafe paths, symlink/junction/reparse-point escapes and non-regular files are rejected. On POSIX, the final candidate file is opened with `O_NONBLOCK` before `fstat` so a FIFO/named pipe cannot block evidence verification; non-regular file types are then rejected. File reads are bounded by `--max-file-bytes`; evidence count is bounded by `--max-evidence`. Secret-shaped values are reported without echoing the suspected secret itself.

Example:

```bash
python -B -I scripts/verify_evidence.py path/to/report.json --root /path/to/trusted/worktree --json
```

Use `--artifact-root` only when a separate trusted artifact directory is intentionally provided. `--strict` returns exit code 3 when evidence remains `unverified`, `blocked` or `NOT_TESTED`; mismatch, rejected path, secret-shaped value or L1 failure returns exit code 1. Normal mode can return 0 for an incomplete result, so callers must inspect `l2_status` and counts rather than treating exit 0 as full verification.

## Provenance levels and limits

- **P0 declared:** typed report record is structurally valid.
- **P1 resolved:** current worktree file and declared hash/line range are consistent.
- **P2 revision-bound:** Git commit/blob identity verification is not implemented in v1.0.0.
- **P3 reproduced/attested:** independent rerun or signed attestation is not implemented.

A `VERIFIED` result in this release candidate is limited to P1/current-worktree evidence. It is not a claim that the evidence was produced by the stated command, that the report author is honest, that a scan found every vulnerability, or that the commit is authentic. `review.independent` remains a declaration and cannot cryptographically prove reviewer independence. Signed result attestations and `--reverify` command-rerun execution are explicitly out of scope for v1.0.0. Likewise, `compare_evaluations.py` verifies the structure and hash/status binding of a supplied verifier-result JSON, but does not authenticate its producer or rerun `verify_evidence.py` — produce verifier results in the same trusted worktree/CI job and do not treat them as cryptographic signatures.

## Legacy migration

`migrate_evaluation.py` and `migrate_security_report.py` create a new v2 output and never overwrite their input or an existing destination. Legacy free-text evidence is preserved as `legacy_text` and remains unverified. Migration does not convert old claims into verified evidence. Do not use migrated v1 runs as release-grade benchmark evidence.

## Future work

Git-backed P2 verification, signed P3 attestations, policy-driven artifact retention, stronger secret scanning, and host-generated evidence attestation require separate design, tests and review. See `plans/evidence-provenance-and-verifier-design.md`.
