# Architecture & Operations Guide

**English** | [简体中文](./architecture_and_ops.zh-CN.md)

## 1. Runtime Modes (`--demo` vs `docker_sumo`)

| Mode | Trigger | Target Environment | Capabilities |
| :--- | :--- | :--- | :--- |
| **`demo_sandbox`** | `--demo` or `EDGETRAFFICSIM_DEMO=1` or when Docker is unavailable | Windows, macOS, Linux laptops & CI | Deterministic 2×3 grid physics, pre-seeded TraCI rollouts, one-click demo login |
| **`docker_sumo`** | Linux/ARM64 host with `sumo-edge-simulation` Docker Compose ready | Edge compute nodes | Executes `docker compose run --rm sumo render ...` with SUMO/TraCI + `step600` checkpoint |

## 2. Layered Configuration & Security

- Public defaults reside in `settings.json` (`host: 127.0.0.1`, `node_label: 192.0.2.10`).
- Local overrides belong in gitignored `settings.local.json` or environment variables (`EDGETRAFFICSIM_ADMIN_USER`, `EDGETRAFFICSIM_ADMIN_PASS`, `EDGETRAFFICSIM_AUTH_TOKEN`, `EDGETRAFFICSIM_DATA_DIR`).
- Read-only MCP diagnostics run over stdio via `python -X utf8 skeleton/mcp_server.py`.
