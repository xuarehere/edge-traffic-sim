# EdgeTrafficSim — Devpost Submission Copy (`Kiroween 2026 · Skeleton Crew`)

> **Anti-Overlap Note**: Target Track is **`Skeleton Crew`** (4th unoccupied track on `31667-kiroween-2026`). Never edit `#1305550` (`net-proxy-tool`, Frankenstein), `#1325351` (`Kiro-Claude-Bridge`, Costume Contest), or `#1325497` (`DockerCraft`, Resurrection).

- **Project Name**: `EdgeTrafficSim`
- **Devpost Submission ID**: `#1325633-edgetrafficsim` (**Submitted**)
- **Public Devpost Page**: `https://devpost.com/software/edgetrafficsim`
- **Elevator Pitch (Tagline)**: `Reusable Edge Control Portal Skeleton powering a Traffic Micro-Simulation Studio and Headless A/B Benchmark CLI.`
- **Category / Track**: `Skeleton Crew`
- **Submitter Type**: `Individual`
- **Registered for Kiroween 2025?**: `No`
- **Repository URL**: `https://github.com/xuarehere/edge-traffic-sim`
- **Release URL**: `https://github.com/xuarehere/edge-traffic-sim/releases/tag/v1.0.0`
- **Video Demo Link**: `https://youtu.be/uNW45hF_vso`
- **Built With Tags**: `python`, `fastapi`, `reinforcement-learning`, `sumo`, `connected-vehicles`, `kiro`, `mcp`, `playwright`, `chartjs`, `vanilla-javascript`

## About the Project (Markdown)

### Inspiration
Urban intersections degrade rapidly when localized bottlenecks stall fixed-time traffic lights and static vehicle routes. At the same time, edge AI control suites often lock authentication, telemetry probing, configuration security, and simulation orchestration inside monolithic scripts. **EdgeTrafficSim** separates a lean, reusable **Edge Control Portal Skeleton (`skeleton/`)** and proves its versatility across **two independent applications**:

1. **App 1 — `apps/traffic-sim-portal/`**: A focused Web Control Portal featuring **Session Login** (with one-click sandbox sign-in), **Cross-Platform Host Overview**, and **Traffic Micro-Simulation Control** (`nt1`–`nt6` interactive bottleneck injection, HeteroGNN-MARL signal policies, CAV dynamic rerouting, 121-step TraCI telemetry, and H.264 playback).
2. **App 2 — `apps/ab-benchmark-cli/`**: A headless A/B Policy & Sensitivity Matrix CLI that imports the exact same `skeleton/` auth/config/simulation/A/B contracts to run multi-scenario sweeps and emit JSON, UTF-8-SIG CSV, and Light/Dark HTML scorecards.

### How We Built It with Kiro
- **EARS Specs -> Correctness Properties -> Automated Tests**: Authored `.kiro/specs/edge-traffic-sim/{requirements,design,tasks}.md` and traced `Property 1`..`Property 6` 1:1 into `tests/test_properties.py`.
- **Steering, Hooks & Read-Only MCP**: Enforced scope boundaries, secret redaction, and EN/zh-CN parity via `.kiro/steering/`, `.kiro/hooks/`, `.kiro/agents/trafficsim-auditor.md`, `kiro-power/power.json`, and `skeleton/mcp_server.py`.

### Zero-Login Verification Instructions for Judges
No Docker or ARM64 hardware required:
```bash
git clone https://github.com/xuarehere/edge-traffic-sim.git
cd edge-traffic-sim
pip install fastapi uvicorn pydantic httpx
python edgetrafficsim.py web --demo --port 8000
```
Open `http://127.0.0.1:8000/login` and click **`⚡ One-Click Sandbox Demo Sign-In`**, or run App 2 directly:
```bash
python edgetrafficsim.py ab --profiles baseline,demand_1.2 --incident nt2 --seed 1000
```
