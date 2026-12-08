# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | Yes       |
| < 1.0   | No        |

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for a security vulnerability.

Report vulnerabilities privately through
[GitHub Security Advisories](https://github.com/mcp-tool-shop-org/prompt-craft/security/advisories/new)
or by email to **64996768+mcp-tool-shop@users.noreply.github.com**.

Include:
- Description of the vulnerability
- Steps to reproduce
- Version affected
- Potential impact

### Response timeline

| Action | Target |
|--------|--------|
| Acknowledge report | 48 hours |
| Assess severity | 7 days |
| Release fix | 30 days |

## Scope

`prompt-craft` (`pcraft`) operates **locally by default**:
- **Data touched:** Contract JSON files, threshold calibration tables, holdout manifests, images you pass in, and provenance receipts/dispositions written under the directory you specify.
- **No network egress from core:** Core contract, gate, and stdlib palette verification import no networking libraries. Optional `[image]` and `[synth]` extras reach user-configured model backends only when installed and explicitly invoked.
- **No secrets handling:** Does not read, store, or transmit credentials.
- **No telemetry:** Collects and sends zero analytics or usage telemetry.

## Dependency Advisories

- **2026-12-08:** `osv-scanner.toml` carries one time-boxed exception (expiring `2027-06-08`) for `PYSEC-2026-2447` (`CVE-2025-69872`, `diskcache <= 5.6.3`, no published upstream fix). `diskcache` is pulled only by `dspy-ai` in the optional `[synth]` extra — never by core or `[dev]` — and requires local write access to the cache directory.

