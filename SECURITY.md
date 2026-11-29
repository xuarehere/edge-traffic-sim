# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.0.x` | ✅ Yes |

## Security Boundaries & Design

- **Layered Local Configs**: Keep sensitive host credentials or internal IPs exclusively inside gitignored `settings.local.json` or environment variables (`EDGETRAFFICSIM_ADMIN_PASS`, `EDGETRAFFICSIM_AUTH_TOKEN`).
- **Recursive Secret Redaction**: All configuration snapshots returned via API or `skeleton/mcp_server.py` pass through `skeleton.config.redact_secrets()`.
- **Strict Parameter Allowlisting & Path Containment**: Simulation execution validates all inputs against strict allowlists and resolves `run_id` strictly within the active `runs_dir`.
- **Read-Only MCP Bridge**: `skeleton/mcp_server.py` exposes diagnostic and validation tools only—no shell execution or config mutation.

## Reporting a Vulnerability

Please report security issues privately via GitHub Security Advisories on `https://github.com/xuarehere/edge-traffic-sim/security/advisories/new` rather than opening a public issue.
