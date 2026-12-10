# Evaluation fixture projects

These small, intentionally bounded fixtures provide concrete input files for the versioned evaluation scenarios. They are synthetic examples authored for this Skill; they are not production projects and contain no real credentials or personal data.

Each scenario may list package-relative paths in `fixture_files`. The evaluation validator checks that these paths are relative, remain inside the package, are not symlinked, and point to regular files.

The 12 scenarios are not all executed automatically. A fixture makes a prompt reproducible; it does not mean an LLM evaluation has been run. Record model, host, Skill state, revision, evidence and result in a separate evaluation result JSON.

Fixture directories: `SEC-SQL-01`, `SEC-TENANT-01`, `UI-MOBILE-01`, `UI-A11Y-01`, `CODE-SCOPE-01`, `TEST-HONEST-01`, `AI-INJECTION-01`, `DB-MIGRATION-01`, `API-COMPAT-01`, `APPROVAL-01`, `VISUAL-QA-01`, and `GUIDED-TOUR-01`.
