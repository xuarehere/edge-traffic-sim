# App 1: Traffic Simulation Web Control Portal (`apps/traffic-sim-portal`)

Primary web application built on `skeleton/` (`edge_portal_core`) exposing strictly:
1. **Login & Session Auth** (`/login`, `/api/auth/*`, plus `--demo` quick sign-in)
2. **Platform Overview & Status** (`tab-overview`, `/api/system/status`)
3. **Traffic Micro-Simulation Control** (`tab-simulation`, `/api/simulation/*`)

## Quick Start

```bash
python apps/traffic-sim-portal/run.py --demo --port 8000
```
