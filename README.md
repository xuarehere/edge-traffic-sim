<div align="center">

![EdgeTrafficSim Hero Banner](./docs/assets/hero-banner.svg)

# EdgeTrafficSim

**Skeleton Crew Dual-App Suite for HeteroGNN-MARL Signal Control & Connected Vehicle Micro-Simulation**

[![Version](https://img.shields.io/badge/version-1.0.0-0284c7.svg)](./CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-38bdf8.svg)](./pyproject.toml)
[![Kiroween 2026: Skeleton Crew](https://img.shields.io/badge/Kiroween%202026-Skeleton%20Crew-7c3aed.svg)](./docs/kiro_en.md)
[![Language: EN / 中文](https://img.shields.io/badge/i18n-EN%20%7C%20%E4%B8%AD%E6%96%87-f59e0b.svg)](./README.zh-CN.md)

**English** | [简体中文](./README.zh-CN.md) · [Quickstart](./QUICKSTART.md) · [Kiro Judge Guide](./docs/kiro_en.md) · [Demos & Media](./docs/demos/README.md)

</div>

---

## Why EdgeTrafficSim?

Urban intersection congestion spikes sharply when a localized bottleneck (accident, lane drop, or work zone) stalls static-route vehicles and fixed-time traffic signals. **EdgeTrafficSim** delivers a clean, modular **Edge Control Portal Skeleton** (`skeleton/`) that powers **two independent applications**:

1. **App 1 — Web Control Portal (`apps/traffic-sim-portal/`)**: Focused strictly on **Session Login**, **Cross-Platform Overview & Host Status**, and **🚦 Traffic Micro-Simulation Control** across a 2×3 six-junction grid (`nt1`–`nt6`) with interactive bottleneck injection, A/B policy evaluation, 121-step TraCI telemetry, video-synced junction phase matrices, and H.264 playback.
2. **App 2 — Headless A/B Policy & Sensitivity Matrix CLI (`apps/ab-benchmark-cli/`)**: Runs multi-scenario policy sweeps (`fixed_time` vs `max_pressure` vs `rl_heterognn + rl_dynamic`) on the same `skeleton/` contract and exports structured JSON, UTF-8-SIG CSV, and standalone Light/Dark HTML scorecards.

> **Zero-Friction Judge & OSS Evaluation**: No ARM64 board or Docker installation required! Run `--demo` on **Windows, macOS, or Linux** to explore the full interactive portal, run fresh 2×3 grid rollouts, and inspect real 121-step TraCI data in under 30 seconds.

---

## 30-Second Quick Try (`--demo` Sandbox)

```bash
git clone https://github.com/xuarehere/edge-traffic-sim.git
cd edge-traffic-sim
pip install fastapi uvicorn pydantic httpx

# Launch App 1 (Web Control Portal) in cross-platform sandbox mode:
python edgetrafficsim.py web --demo --port 8000
```

Open **`http://127.0.0.1:8000/login`** and click **`⚡ One-Click Sandbox Demo Sign-In`** (or sign in with `admin` / `admin123`).

### Run App 2 (Headless A/B Benchmark CLI)

```bash
python edgetrafficsim.py ab --profiles baseline,demand_1.2 --incident nt2 --seed 1000
```

Outputs `ab_matrix.json`, `ab_matrix.csv`, and `ab_scorecard.html`.

---

## Architecture (`Skeleton Crew` Dual-App Layout)

![EdgeTrafficSim Architecture](./docs/assets/architecture.svg)

| Layer | Directory | Responsibilities |
| :--- | :--- | :--- |
| **Core Skeleton** | [`skeleton/`](./skeleton) | Cookie/Bearer auth (`auth.py`), layered `*.local.json` config & recursive secret redaction (`config.py`), Win/macOS/Linux host probe (`system_probe.py`), EN/zh-CN parity validator (`i18n.py`), simulation contract & A/B math (`sim_contract.py`), deterministic 2×3 sandbox (`demo_engine.py`), and read-only stdio MCP server (`mcp_server.py`) |
| **App 1: Web Portal** | [`apps/traffic-sim-portal/`](./apps/traffic-sim-portal/README.md) | FastAPI backend + WCAG AA Light/Dark UI with `EN \| 中文` toggle for Login, Overview & Status, and Traffic Micro-Simulation Control |
| **App 2: A/B Matrix CLI** | [`apps/ab-benchmark-cli/`](./apps/ab-benchmark-cli/README.md) | Batch policy & sensitivity sweep CLI generating JSON, CSV, and HTML scorecards from `skeleton/` |
| **SUMO RL Engine** | [`sumo-edge-simulation/`](./sumo-edge-simulation/README.md) | Optional Docker Compose SUMO + TraCI + HeteroGNN-MARL (`step600` checkpoint) execution engine |

---

## Measured A/B Benchmark (`demand_1.2` + `nt2` Bottleneck)

In a `1.2×` peak-demand scenario with a `2.5 m/s` speed bottleneck injected at junction `nt2`, real TraCI rollout telemetry demonstrates the advantage of **HeteroGNN-MARL Signal Control + CAV Spatio-Temporal Rerouting** over **Fixed-Time + Static Routing**:

| Evaluation Metric | Fixed-Time + Static (`sim_234501`) | HeteroGNN-MARL + Dynamic (`sim_234753`) | Measured Delta |
| :--- | :---: | :---: | :---: |
| **Network Throughput** | `281 veh` | **`323 veh`** | **`+42 veh (+14.9%)`** |
| **Average Queue Wait Delay** | `30.38 s` | **`11.38 s`** | **`-19.00 s (-62.5%)`** |
| **Average Network Speed** | `4.08 m/s` | **`4.82 m/s`** | **`+0.74 m/s (+18.1%)`** |
| **Average Travel Time** | `259.7 s` | **`246.6 s`** | **`-13.1 s (-5.0%)`** |
| **CAV Autonomous Detours** | `0` | **`891`** | **`+891 detours`** |
| **Path Predictability** | `55.0%` | **`65.2%`** | **`+10.2%`** |

---

## Live Demo Gallery & Walkthrough

- **Recorded Walkthrough Video**: [`docs/demos/videos/edgetrafficsim_demo.mp4`](./docs/demos/videos/edgetrafficsim_demo.mp4) (`1280×720 H.264`)
- **SUMO Headless RL Case Video**: [`docs/demos/videos/case_simulation_v3_rl_h264.mp4`](./docs/demos/videos/case_simulation_v3_rl_h264.mp4) (`1280×720 H.264`)
- Full screenshot gallery & telemetry index: [`docs/demos/README.md`](./docs/demos/README.md)

---

## Kiro 2026 & Read-Only MCP Integration

- **EARS Specs & Traceability**: [`.kiro/specs/edge-traffic-sim/`](./.kiro/specs/edge-traffic-sim/requirements.md) (`requirements.md`, `design.md`, `tasks.md`) mapped 1:1 to automated tests in [`tests/test_properties.py`](./tests/test_properties.py).
- **Steering, Hooks & Auditor Agent**: [`.kiro/steering/`](./.kiro/steering/01-architecture-skeleton.md), [`.kiro/hooks/`](./.kiro/hooks/pre-commit-hygiene.json), and [`.kiro/agents/trafficsim-auditor.md`](./.kiro/agents/trafficsim-auditor.md).
- **Read-Only MCP Server**: Configure [`docs/kiro/mcp.json`](./docs/kiro/mcp.json) or run `python edgetrafficsim.py mcp`.
- **Judge Navigation**: Read [`docs/kiro_en.md`](./docs/kiro_en.md) ([中文](./docs/kiro.md)).

---

## Documentation Index

- [Quickstart Guide](./QUICKSTART.md) ([快速开始](./QUICKSTART.zh-CN.md))
- [Documentation Hub](./docs/README.md)
- [Architecture & Operations](./docs/architecture_and_ops.md) ([架构与运维](./docs/architecture_and_ops.zh-CN.md))
- [Kiro Judge Guide](./docs/kiro_en.md) ([Kiro 评审指南](./docs/kiro.md))
- [Demo Media & Reproduction](./docs/demos/README.md)
- [Security Policy](./SECURITY.md) · [Contributing](./CONTRIBUTING.md) · [Changelog](./CHANGELOG.md) · [MIT License](./LICENSE)
