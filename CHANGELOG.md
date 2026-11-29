# Changelog

All notable changes to **EdgeTrafficSim** are documented in this file.

## [1.0.0] - 2026-11-29

### Added
- **Skeleton Crew Dual-App Architecture**:
  - Reusable `skeleton/` (`edge_portal_core`) providing auth, layered `*.local.json` configuration with recursive secret redaction, cross-platform host telemetry (`system_probe`), bilingual catalog validation (`i18n`), simulation contract & A/B diff builder (`sim_contract`), deterministic 2×3 grid sandbox engine (`demo_engine`), and read-only stdio MCP server (`mcp_server`).
  - **App 1 (`apps/traffic-sim-portal/`)**: Focused Web Control Portal retaining strictly **Login/Auth**, **Platform Overview & Status**, and **Traffic Micro-Simulation Control** (`nt1`–`nt6` interactive bottleneck injector, 4 presets, 14 traffic profiles, 121-step telemetry, live 6-junction phase matrix, Chart.js benchmarks & dynamics, H.264 playback).
  - **App 2 (`apps/ab-benchmark-cli/`)**: Headless A/B Policy & Sensitivity Matrix CLI outputting CSV, JSON, and standalone Light/Dark HTML scorecards.
- **Cross-Platform `--demo` Sandbox & Bilingual WCAG UI**:
  - Instant zero-Docker sandbox mode on Windows, macOS, and Linux (`demo.bat`, `demo.sh`, `edgetrafficsim.py web --demo`).
  - English-default UI & documentation with runtime `EN | 中文` toggle and WCAG AA (`>= 4.5`) Light/Dark themes.
- **Kiro 2026 Harness & Automated Verification**:
  - `.kiro/specs/edge-traffic-sim/{requirements,design,tasks}.md`, `.kiro/steering/`, `.kiro/hooks/`, `.kiro/agents/trafficsim-auditor.md`, `kiro-power/power.json`, and `tests/test_properties.py` (`Property 1`..`Property 6`).
