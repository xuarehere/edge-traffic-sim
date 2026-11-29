# EdgeTrafficSim Requirements (EARS Syntax)

## R1 — Authentication & Zero-Friction Sandbox Access
- **R1.1**: WHEN an unauthenticated client requests `/api/auth/me`, `/api/system/status`, or `/api/simulation/*` (excluding public static assets or explicitly scoped media preview), THE System SHALL reject the request with HTTP `401`.
- **R1.2**: WHEN valid credentials are submitted to `POST /api/auth/login`, THE System SHALL authenticate via constant-time comparison and issue a session cookie and token.
- **R1.3**: WHILE running in `--demo` sandbox mode, WHEN a reviewer invokes `POST /api/auth/demo-login` or clicks **One-Click Sandbox Demo Sign-In** on `/login`, THE System SHALL authenticate the demo session without requiring external credentials or Docker hosts.

## R2 — Cross-Platform Host Probe & Secret Redaction
- **R2.1**: WHEN `GET /api/system/status` is invoked on Windows, Linux, or macOS, THE System SHALL return CPU architecture, memory utilization, disk capacity, and simulation backend readiness (`demo_sandbox` or `docker_sumo`) without raising OS-specific errors.
- **R2.2**: WHEN `PortalConfig.to_public_dict()` or `redact_secrets()` serializes configuration dictionaries at any nesting depth, THE System SHALL mask keys matching `password`, `token`, `secret`, `api_key`, `private_key`, or `ssh_pass` with `"******"` while preserving `None`.

## R3 — Interactive 2x3 Grid Simulation & Parameter Allowlisting
- **R3.1**: WHEN `POST /api/simulation/run` receives any parameter outside the strict allowlists (`14` profiles, `3` signal policies, `2` routing modes, `3` RL objectives, `7` incident nodes `none`/`nt1..nt6`, `episodes` in `[1..4]`, `seed` in `[0..2147483647]`, `fps` in `[5..15]`), THE System SHALL reject the request with HTTP `400`.
- **R3.2**: WHEN a run identifier containing path traversal segments (`..`, `/`, `\`, leading `.`) is passed to any run inspection, download, or deletion endpoint, THE System SHALL reject it with HTTP `400` or `403`.
- **R3.3**: WHEN identical simulation parameters and `seed` are executed in the `--demo` sandbox engine, THE System SHALL produce identical summary metrics, 121-step telemetry, and decision counts.

## R4 — Quantitative A/B Comparison & 121-Step Telemetry
- **R4.1**: WHEN `GET /api/simulation/metrics/{run_id}` or `GET /api/simulation/compare` evaluates an `rl_heterognn + rl_dynamic` run against a `fixed_time + static_route` baseline under the same `demand_1.2` + `nt2` bottleneck scenario, THE System SHALL report strictly positive throughput gain, lower average wait delay, and non-zero CAV reroutes for the RL strategy.
- **R4.2**: WHEN `step_metrics.csv` is loaded, THE System SHALL expose `node_phases` and `node_queues` for all six junctions (`nt1`..`nt6`) across every recorded step.

## R5 — Skeleton Crew Dual-App Determinism
- **R5.1**: WHEN App 1 (`apps/traffic-sim-portal`) and App 2 (`apps/ab-benchmark-cli`) operate on the same scenario parameters and seed via `skeleton/`, BOTH Applications SHALL produce identical simulation artifacts and A/B deltas.

## R6 — English-Default Bilingual Parity & Read-Only MCP Safety
- **R6.1**: THE System SHALL default all UI views, CLI help, and documentation to English while maintaining 100% key and `{placeholder}` parity between `en.json` and `zh-CN.json`.
- **R6.2**: WHEN Kiro or an external agent invokes any tool in `skeleton/mcp_server.py`, THE MCP Server SHALL execute strictly read-only inspection and validation without mutating simulation state or host configuration.
