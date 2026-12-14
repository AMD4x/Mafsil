# Changelog

## 0.1.3 — 2026-12-14

Security and dependency maintenance release.

- Pin Go 1.27.5 for the three native release builds.
- Update the MCP Go SDK to v1.9.1, `golang.org/x/sys` to v0.51.0 and the transitive JSON Schema dependency to v0.4.4; refresh third-party notices.
- Trigger dependency maintenance after a failed scheduled security audit and directly call the validated auto-merge workflow after a maintenance pull request is published. Release publication remains manual.

## 0.1.2 — 2026-12-02

Security and dependency maintenance release.

- Prepare weekly Go/module updates and cross-platform third-party notices before opening a single maintenance PR, with isolated write permissions and explicit full CI dispatch.
- Keep Dependabot responsible for grouped GitHub Actions updates and prevent duplicate Go PR generation.
- Audit committed dependencies daily and recheck release source commits on all three native platforms before publication, preserving existing CI and release verification.
- Pin Go 1.27.4 to address GO-2026-6859, update the MCP Go SDK to v1.9.0 and `golang.org/x/sys` to v0.50.0, refresh transitive dependencies and regenerate legal notices.

## 0.1.1 — 2026-11-02

Security, dependency and installation maintenance release.

- Rebuild all three native binaries with Go 1.27.3, addressing reported Go standard-library vulnerabilities present in the previous toolchain.
- Update `golang.org/x/sys` from v0.48.0 to v0.49.0 and synchronize the corresponding third-party license notice.
- Update Staticcheck to v0.8.2 and refresh the pinned GitHub Actions for Python setup and artifact upload/download.
- Ship the stable latest-release bootstraps and clearer install/update instructions developed after v0.1.0; preserve the user's workspace, configuration and scratch files.
- Make distribution and installer tests read the release version from `VERSION`, preventing stale hard-coded version checks.
- Verify the release with native Windows amd64, Linux amd64 and Linux arm64 CI, race and vulnerability scans, installer rollback fixtures, and bounded fuzzing.

## Installer and documentation updates — 2026-10-03

- Stable one-command bootstrap entrypoints select the latest published release and verify its installer before execution. Running the same command again updates an existing installation.
- Installation, workspace setup and MCP connection are separate steps. Workspace prompts use an existing folder chosen by the user, with no assumed drive or project path.
- Keep configuration alongside Mafsil, outside the workspace; updates and uninstall preserve user configuration and scratch data.
- Native bootstrap checks cover corrupted downloads, release selection, README setup and updates. Upgrade fixtures exercise replacement from a simulated older executable.

## 0.1.0 — 2026-10-03

First public release.

- Workspace-scoped MCP file tools with read-only defaults and separately enabled mutations/execution.
- Conditional exact edits, creates, moves and deletes with bounded preparation and rollback.
- Shared process/session tools with Windows Job Objects and ConPTY, Linux process groups and PTY.
- Bounded output replay, stdin cancellation, session timeouts and terminal resizing.
- Modern and legacy MCP compatibility through the official Go SDK.
- Per-user terminal installers, verified raw binaries, update rollback and conservative uninstall.
- Original light/dark identity, editable vector assets and Windows executable resources.
- Native Windows amd64, Linux amd64 and Linux arm64 CI with race checks, security scans, packaged binary tests and installer fixtures.
- Structured bug, setup-help and feature-request forms, with a separate private security reporting channel.
- Verified release artifacts with SHA-256 integrity checks, public download verification and native installer validation.
