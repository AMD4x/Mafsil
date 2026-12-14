# Validation status

Mafsil is validated on native Windows amd64, Linux amd64 and Linux arm64 runners. CI covers the server, file and process behavior, packaging, installers and protocol integration before release artifacts are published.

## Release validation

The **v0.1.3** source uses Go 1.27.5, MCP Go SDK v1.9.1, updated dependencies and regenerated third-party notices for all supported targets. Check the latest published release for the version available to download. Native CI runs on Windows amd64, Linux amd64 and Linux arm64; independent daily audits check for vulnerabilities, and the release workflow requires fresh native security audits before publication, verifies the public download checksums and performs real installation/update/uninstallation checks.

- [Latest published release](https://github.com/AMD4x/Mafsil/releases/latest)
- [CI workflow and history](https://github.com/AMD4x/Mafsil/actions/workflows/ci.yml)
- [Release verification workflow](https://github.com/AMD4x/Mafsil/actions/workflows/release.yml)
- [Daily security audit](https://github.com/AMD4x/Mafsil/actions/workflows/security.yml)

## What CI validates

| Area | Coverage | Known limits |
| --- | --- | --- |
| Windows amd64 | Go unit/integration and race tests, process trees, PowerShell state, pipes, ConPTY input/resize, packaged binary and installer fixtures | Not every Windows version or filesystem configuration is individually qualified |
| Linux amd64 | Go unit/integration and race tests, PTY/process behavior, permissions/xattrs, special files, packaged binary and installer fixtures | Not every distribution or filesystem is individually qualified |
| Linux arm64 | Native ARM64 runtime, race, packaging and installer checks | Results apply to the tested hosted environment, not every ARM64 system |
| MCP | Protocol fixtures, official SDK client and compiled stdio/EOF checks | Third-party client behavior can differ |
| Files | Native metadata, links, revision checks, failure recovery and cancellation cases | Exotic/network filesystems and hostile concurrent writers remain outside the guarantee |
| Installer | Offline transaction fixtures plus public HTTPS install, update and uninstall checks | Crash recovery can still require manual repair |
| Distribution | Build metadata, binary headers, manifest/checksum validation and public asset verification | Binaries are not independently code-signed |
| Input resilience | Malformed frames, cancellation/backpressure fixtures and bounded fuzzing | Fuzzing is not exhaustive |
| Static/security | `go vet`, pinned Staticcheck and `govulncheck`; independent daily native vulnerability audits and fresh audits before publication | Vulnerability results reflect the database available when each audit runs |
| Tunnel | Local stdio side of the integration | Live hosted-account/tunnel connectivity is not part of the automated suite |

Tests use temporary directories and isolated fixtures. Installer validation does not register background services or persistent startup integration. The [CI workflow](../.github/workflows/ci.yml) repeats the relevant checks for new commits, and the [release workflow](../.github/workflows/release.yml) verifies the selected CI artifacts again before and after publication.
