# Dependency maintenance

## Ownership and schedule

GitHub Actions runs all maintenance; no additional hosted updater or external service is required.

| Component | Owner | Schedule |
| --- | --- | --- |
| Go toolchain, Go modules and generated notices | `dependency-maintenance.yml` | Weekly, Monday 07:41 UTC, or manual dispatch from `main` |
| GitHub Actions commit pins | Dependabot, one grouped PR | Monthly |
| Vulnerability audit of committed Go/modules | `security.yml` | Daily 06:23 UTC, or manual dispatch |
| Vulnerability audit of a release source commit | `release.yml` | Before every publication, on all three native platforms |

Do not enable another Go version updater alongside this workflow. The `gomod` entry in `dependabot.yml` sets the version PR limit to zero and ignores all module names for PR generation. The name-based ignore also applies to Dependabot security PRs, preventing a second Go writer even if automatic security updates are enabled in repository settings. This routes update preparation through maintenance; it does not disable vulnerability detection. Keep GitHub's dependency graph, vulnerability alerts and security advisory reporting enabled. The daily audit remains independent of update PR generation and fails visibly when a committed dependency or the Go standard library has a reachable vulnerability. See GitHub's [Dependabot option semantics](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference#ignore--).

All runtime modules remain at exact versions in `go.mod` with checksums in `go.sum`. Actions use full commit SHAs, and Staticcheck, govulncheck and the Windows resource generator retain explicit versions. Discovery of a new version does not change the committed version until a reviewed PR passes CI and is merged.

## Preparing and publishing an update

The read-only preparation job selects the latest official stable Go release from `go.dev` without downgrading, installs that exact version, updates modules within their existing module paths, tidies and verifies the graph, and regenerates `THIRD_PARTY_NOTICES.md`. Major module changes requiring a new `/vN` import path remain manual work. A module that changes APIs can cause verification to fail; this intentionally stops publication until compatibility is reviewed.

Notice generation collects the union of linked modules for Windows amd64, Linux amd64 and Linux arm64, includes the exact Go runtime version and upstream legal texts, and rejects replacement modules requiring legal review. The same notice file must pass on every native CI runner and ships unchanged in all release candidates.

Preparation runs the standard verification suite, race detection, Staticcheck and govulncheck before making an artifact. A separate publication job accepts only `go.mod`, `go.sum` and `THIRD_PARTY_NOTICES.md`. It never executes artifact contents. Only that job has `contents: write`, `pull-requests: write` and `actions: write`; the latter is required to dispatch the full CI workflow. Checkouts never persist credentials, and push credentials exist only in the Git subprocess environment.

The reserved branch `automation/go-dependencies` produces at most one open PR. Each run rebuilds the update from current `main`, refuses to overwrite a foreign branch or commit, and uses an exact Git push lease to detect concurrent edits. If `main` advances during preparation, publication fails and must be rerun. Identical update trees reuse the existing commit. If PR creation or CI dispatch failed after a push, rerunning maintenance recovers without opening a duplicate PR.

GitHub suppresses ordinary push/PR workflow triggers for changes made using `GITHUB_TOKEN`. The publisher therefore explicitly dispatches `ci.yml` on the maintenance branch, for the actual PR head. It avoids a duplicate dispatch when CI is pending/running or already successful on that commit. No merge or check bypass is performed. The full Windows amd64, Linux amd64 and Linux arm64 matrix, packaging, installer checks and bounded fuzzing remain required before merge.

## Repository setup and recovery

Allow GitHub Actions to create pull requests in the repository's **Settings → Actions → General → Workflow permissions**. Leave the default token read-only; the workflow requests elevated permissions only for its publication job. An organization policy can still prohibit PR creation. No PAT, app installation or additional secret is needed.

Keep branch protection and required checks on `main`. The automation branch must accept the maintenance bot's narrowly scoped updates; do not apply a rule forbidding all force pushes to that reserved branch. The main branch is never pushed by the publisher. Reviewers should change the maintenance implementation on `main`, then rerun maintenance instead of manually committing to the reserved branch.

Both **Dependency maintenance** and **Daily security audit** support manual dispatch. A failing daily audit is not silenced by an update job and does not depend on a source push. GitHub's scheduled workflows can be delayed or disabled after repository inactivity; monitor the Actions page and re-enable schedules when needed. Repository notification preferences determine who receives workflow-failure notifications.

CI and audits enforce the pinned Go toolchain to prevent silent upgrades. A failed update or audit is a failure to investigate, never a reason to add exclusions, suppress findings or merge without the required checks.
