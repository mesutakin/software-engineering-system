# Installing SES — Software Engineering System

The release is an Agent Skills-compatible folder package. Extract the ZIP so the `ses/` directory is available. The Skill's directory name must match its `SKILL.md` frontmatter `name: ses`. The installer is written in Python's standard library and supports Python 3.9+.

## 1. Preview installation

Run from the extracted `ses/` directory. Preview the user-level targets first; dry-run does not modify the file system:

```bash
python3 -B -I scripts/install.py --target all --scope user --dry-run
```

On Windows PowerShell:

```powershell
py -3 -B -I .\scripts\install.py --target all --scope user --dry-run
```

## 2. Install to your user profile

When the preview shows the intended locations:

```bash
python3 -B -I scripts/install.py --target all --scope user
```

PowerShell:

```powershell
py -3 -B -I .\scripts\install.py --target all --scope user
```

The installer copies both the main `ses` Skill and its separately selectable `ses-help` companion into the corresponding host Skills directories. Shared physical directories are deduplicated. It does not configure models, API keys, provider settings, plugins, MCP servers, extensions, permissions, cloud sync or accounts. User-scope destinations may follow an intentionally configured parent-directory symlink/junction in the current user profile; treat that destination as trusted user configuration. Project-scope installs apply stricter in-project symlink/junction/reparse-point checks.

## 3. Install only selected hosts

Supported installer target names:

| Target | Project location | User location | Notes
|---|---|---|---
| `antigravity` | `.agents/skills/` | `~/.gemini/config/skills/` | Shared App/CLI Skill path
| `claude` | `.claude/skills/` | `~/.claude/skills/` | Claude Code native Skill directory
| `codex` | `.agents/skills/` | `~/.agents/skills/` or `$CODEX_HOME/skills/` | Codex native Skill directory
| `cursor` | `.agents/skills/` | `~/.agents/skills/` | Uses Cursor-supported shared Agent Skills discovery path to avoid duplicate copies
| `copilot` | `.github/skills/` | `~/.copilot/skills/` | VS Code Copilot documented locations; other Copilot surfaces can differ
| `deepseek` | `.agents/skills/` | Codex Skill directory | Alias for use when DeepSeek is configured as the Codex model provider; not standalone DeepSeek Chat integration
| `windsurf` | `.agents/skills/` | `~/.agents/skills/` | Cross-agent discovery path is documented; SES-specific Cascade smoke test not performed
| `all` | all unique project paths | all unique user paths | Includes the documented-but-un-smoke-tested Windsurf path and DeepSeek-via-Codex provider alias, with warnings

For a single host, substitute its name for `all`, e.g.:

```bash
python3 -B -I scripts/install.py --target claude --scope user
python3 -B -I scripts/install.py --target cursor --scope user
```

## 4. Project-level installation

Use this when the Skill should be shared with a repository. Provide an existing project directory that is not the extracted SES source directory:

```bash
python3 -B -I /absolute/path/to/ses/scripts/install.py \
  --target all --scope project --project-root /absolute/path/to/your-project --dry-run
```

After checking the preview, run the same command without `--dry-run`. Project installs use copy mode only; project-scope symlink mode is intentionally disabled to avoid committing links to mutable local source folders.

## 5. Help and task routes

After installation, select the Skill using the active host's native mechanism:

- Antigravity App/CLI: `/ses` or `/ses-help`. The CLI supports `/skills reload` after adding Skills during a session.
- Claude Code: `/ses` or `/ses-help`.
- Codex: `$ses` or `$ses-help`, or select from the Skill picker.
- Cursor: type `/` in Agent chat and select the desired Skill.
- GitHub Copilot: use Agent Skills discovery/selection in the applicable Copilot harness; no universal custom `/ses` slash command is claimed.
- DeepSeek: configure DeepSeek as the Codex provider separately, then use Codex Skill selection. The installer does not edit Codex configuration or handle API keys.
- Windsurf/Cascade: the official documentation index lists a Skills guide and the shared `.agents/skills/` cross-agent path is documented. SES-specific runtime behavior has not been smoke-tested; verify the active Cascade build and use the manual-reference fallback if discovery fails.

`ses-help` lists top-level routes and the minimum reference files. Task routes are arguments to `ses`, not separate slash commands. For example: `security audit`, `ui review`, `project init`, `visual qa`, `release check`.

Terminal help is available from the extracted or installed main Skill folder:

```bash
python3 -B -I scripts/ses_cli.py help
python3 -B -I scripts/ses_cli.py help security
python3 -B -I scripts/ses_cli.py help ui
```

This is a Python helper, not a global executable named `ses`.

## 6. Update a managed installation

Use `--update` with the same target/scope as the original installation. The installer validates the managed manifest, stages the update, preserves non-colliding user-added files, and keeps a recoverable backup. It refuses ambiguous collisions or an invalid managed manifest.

```bash
python3 -B -I scripts/install.py --target all --scope user --update --dry-run
python3 -B -I scripts/install.py --target all --scope user --update
```

If only the main Skill is desired, add `--no-help`. This also skips companion installation/update.

## 7. Replacement and recovery

Use `--force` only after reviewing the exact destination. An unmanaged or unknown directory requires an interactive exact confirmation; `--yes` does not bypass that safeguard. The installer keeps a backup before activating a replacement. Do not remove the backup until the installed Skill is verified.

If a managed update fails, inspect the printed backup and target paths before retrying. Never point the installer at a broad folder, home directory, repository root or path containing user data.

## 8. Integrity and limits

`PACKAGE_MANIFEST.json` records file hashes and exact package contents. It detects accidental or unauthorized drift relative to the manifest, but it is not signed and does not prove publisher identity. Obtain releases from a trusted source and review scripts before running them. Because `build_release.py` writes ZIP entries with local filesystem timestamps, rebuilding from the same source tree at different times or checkouts can yield a different `.zip` SHA-256 digest; verify the published `.sha256` against the exact release archive and compare per-file hashes in `PACKAGE_MANIFEST.json`.

The installer excludes repository-only branding files, local `.env` data, bytecode, caches and temporary files. It installs Skills as files; the host still controls discovery, model routing, invocation, tool access, remote/cloud sync and automatic triggering. Restart or reload the host if a newly installed Skill does not appear.

## 9. Project Engine and other utilities

Use the main Skill's `references/ai-platform-file-map.md` to share only the files relevant to a task. For project scaffolding, run `scripts/project_bootstrap.py inspect` first, review the proposed plan, and use `--apply` only after verifying the target. Run `scripts/project_memory.py check` before trusting generated project-memory files.

For the full validation commands and evaluation protocol, see [README](README.md), [Evaluation guide](evaluations/README.md) and [Platform adapters](references/platform-adapters.md).
