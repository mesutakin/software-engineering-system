# Security Policy

## Supported version

Security fixes are developed against the latest released version. Users should update to the latest verified release after reviewing its changes.

## Reporting a vulnerability

Please do not publish exploit details, credentials, private project data, or a working proof of concept in a public issue. Use GitHub's private vulnerability reporting feature for this repository when it is enabled. If private reporting is unavailable, contact the repository maintainer through a private channel listed on the GitHub profile before disclosure.

Include the affected version/commit, impact, preconditions, reproduction summary, and any mitigation. Do not include real secrets or third-party data.

## Security design

The package uses read-only discovery by default, explicit write switches for bootstrap, standard-library helpers, bounded file reads, symlink/junction checks, and conservative installation behavior. These controls reduce risk but do not prove that a host agent, project, optional capability, or memory file is safe.

Third-party Skill/Agent definitions, plugin packages, MCP servers, binaries, hooks, workflows, and scripts must be reviewed before they are loaded or executed. Never treat capability metadata as authorization.
