# Optional Capability Safety Profiles

The core Skill does not automatically install, start, or invoke external capability providers. Use these profiles when a user explicitly asks to evaluate an optional integration.

## Persistent code indexers

- Verify official provenance, release source, hashes/signatures, build provenance, dependencies, and update path.
- Inspect binary behavior and network access; a local or standard-I/O transport does not prove that the executable has no outbound network behavior.
- Explain what files are read, what data is persisted, where it is stored, whether updates are incremental, and how to remove it.
- Indexing changes persistent state. Obtain explicit approval for the exact target and operation before running it.
- Keep machine-generated graph databases separate from curated Markdown project memory.

## Browser and UI automation

Default to read-only observation. Script evaluation, navigation that mutates state, cookie/local-storage changes, file upload, form submission, account changes, payments, purchases, and production writes require explicit approval of the target and action. Do not expose session cookies or authentication material in logs or memory.

## Security automation

Review source, required daemons, local/remote service dependencies, network destinations, scopes, data retention, license, output format, and false-positive behavior. Never upload proprietary code or secrets to an external scanner without explicit user approval. A scanner result is evidence to triage, not a proof of security.

## Workflow runners and hooks

Inspect the exact workflow file and every command it can reach, including indirect scripts, environment variables, credentials, network access, and trigger conditions. Run only the approved workflow in a bounded environment; do not execute an unreviewed workflow because another Skill recommends it.

## Multi-agent orchestration

Use only when parallel tasks are independent and the user opts in. Bound the number of workers, task scope, time, tokens/cost, filesystem ownership, and tool permissions. Avoid concurrent edits to the same files. Require a human-visible synthesis and independent final verification; more agents do not automatically improve accuracy.
