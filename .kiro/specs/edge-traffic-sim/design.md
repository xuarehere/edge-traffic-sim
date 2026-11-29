# EdgeTrafficSim Design & Correctness Properties

## Architecture Overview (`Skeleton Crew` Dual-App Foundation)

- **`skeleton/` (`edge_portal_core`)**: Single source of truth for auth (`auth.py`), layered `*.local.json` config + recursive secret scrubbing (`config.py`), cross-platform host probe (`system_probe.py`), bilingual catalog validator (`i18n.py`), simulation contract + A/B diff builder (`sim_contract.py`), deterministic sandbox engine (`demo_engine.py`), and read-only stdio MCP server (`mcp_server.py`).
- **App 1 (`apps/traffic-sim-portal/`)**: FastAPI + Web Portal retaining **Login**, **Platform Overview & Status**, and **Traffic Micro-Simulation Control** (`tab-simulation`).
- **App 2 (`apps/ab-benchmark-cli/`)**: Headless A/B Policy & Sensitivity Matrix runner producing CSV, JSON, and Light/Dark HTML scorecards.

## Numbered Correctness Properties

- **Property 1 (Config Secret Redaction Boundary)** — *Validates R2.2*:
  For any nested dictionary/list containing secret keys (`password`, `token`, `secret`, `api_key`, `private_key`, `ssh_pass`), `redact_secrets()` replaces every non-`None` scalar value with `"******"` while keeping `None` as `None` and leaving non-secret fields intact.
- **Property 2 (Path Traversal Containment)** — *Validates R3.2*:
  For any `run_id` containing `/`, `\`, `..`, or empty/dot-prefixed names, `safe_run_dir(runs_root, run_id)` MUST raise `ValueError` or `PermissionError` and never return a path outside `runs_root.resolve()`.
- **Property 3 (Allowlist Parameter Rejection & Determinism)** — *Validates R3.1, R3.3*:
  `validate_sim_params()` rejects any out-of-range or unknown parameter, and repeated executions of `run_sandbox_simulation()` with identical valid inputs and `seed` produce bit-for-bit identical KPI summaries and 121-step counts.
- **Property 4 (RL + Dynamic Rerouting Dominance Under Bottleneck)** — *Validates R4.1*:
  Under `demand_1.2` + `nt2` bottleneck at identical `seed`, `rl_heterognn + rl_dynamic` achieves strictly higher `throughput_veh`, strictly lower `wait_time_s`, and `rerouted_total > 0` compared to `fixed_time + static_route` (`rerouted_total == 0`).
- **Property 5 (Skeleton Crew Dual-App Contract Parity)** — *Validates R5.1*:
  App 1 (`traffic-sim-portal`) and App 2 (`ab-benchmark-cli`) yield identical `build_ab_comparison` deltas when consuming the same `skeleton/` contract and seed.
- **Property 6 (Bilingual Catalog & Placeholder Parity)** — *Validates R6.1*:
  `check_catalog_parity(en.json, zh-CN.json)` guarantees identical key sets and identical `{placeholder}` variable sets across every localized entry.
