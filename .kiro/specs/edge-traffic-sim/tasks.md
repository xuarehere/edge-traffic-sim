# EdgeTrafficSim Implementation & Verification Tasks

- [x] **T1 — Skeleton Core Extraction (`skeleton/`)**: `auth.py`, `config.py`, `system_probe.py`, `i18n.py`, `sim_contract.py`, `demo_engine.py`, `mcp_server.py`.
- [x] **T2 — App 1 Portal Trimming & Bilingual Upgrade (`apps/traffic-sim-portal/`)**: Login + Overview + Traffic Micro-Simulation Control only; English-default + `EN | 中文` toggle + WCAG AA Light/Dark theme.
- [x] **T3 — App 2 Headless A/B Benchmark CLI (`apps/ab-benchmark-cli/`)**: Multi-scenario sweep + CSV/JSON/HTML scorecard built on `skeleton/`.
- [x] **T4 — Kiro Harness & Property Tests (`tests/test_properties.py`)**: All 6 numbered properties mapped 1:1 to automated tests.
- [x] **T5 — OSS Release & Quality Gates**: Secret scan (`0 findings`), i18n parity, WCAG contrast (`>= 4.5`), SVG validation, H.264 walkthrough video, and CI/CD workflows.
