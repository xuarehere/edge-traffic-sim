# Kiro 2026 Judge Navigation Guide (`Skeleton Crew`)

**English** | [简体中文](./kiro.md)

## 1. Skeleton Crew Dual-App Proof

**EdgeTrafficSim** implements the **Kiroween 2026 `Skeleton Crew`** pattern:
- **Core Skeleton (`skeleton/`)**: Provides shared authentication (`auth.py`), layered config & secret redaction (`config.py`), cross-platform host probe (`system_probe.py`), bilingual catalog validation (`i18n.py`), simulation allowlist & A/B math (`sim_contract.py`), deterministic 2×3 sandbox (`demo_engine.py`), and read-only stdio MCP server (`mcp_server.py`).
- **Application 1 (`apps/traffic-sim-portal/`)**: Full interactive FastAPI + Web Portal retaining strictly **Login**, **Platform Overview & Status**, and **Traffic Micro-Simulation Control**.
- **Application 2 (`apps/ab-benchmark-cli/`)**: Standalone Headless A/B Policy & Sensitivity Matrix CLI generating CSV, JSON, and Light/Dark HTML scorecards.

## 2. Requirements -> Design Properties -> Tests Traceability

| Requirement | Property | Automated Proof |
| :--- | :--- | :--- |
| **R2.2** (Recursive secret redaction) | Property 1 | `tests/test_properties.py::test_property_1_secret_redaction_boundary` |
| **R3.2** (Path traversal containment) | Property 2 | `tests/test_properties.py::test_property_2_path_traversal_containment` |
| **R3.1, R3.3** (Allowlist & determinism) | Property 3 | `tests/test_properties.py::test_property_3_allowlist_and_determinism` |
| **R4.1** (RL + Dynamic dominance under bottleneck) | Property 4 | `tests/test_properties.py::test_property_4_rl_dominance_under_bottleneck` |
| **R5.1** (Dual-app contract parity) | Property 5 | `tests/test_properties.py::test_property_5_dual_app_contract_parity` |
| **R6.1** (EN / zh-CN key & placeholder parity) | Property 6 | `tests/test_properties.py::test_property_6_bilingual_catalog_parity` |

## 3. Zero-Login Verification Commands

```bash
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
python -X utf8 edgetrafficsim.py web --demo --port 8000
python -X utf8 edgetrafficsim.py ab --profiles baseline,demand_1.2 --incident nt2 --seed 1000
```
