# EdgeTrafficSim Demos, Videos & Telemetry Catalog

## 1. H.264 Videos (`docs/demos/videos/`)

| File | Codec & Pixel Format | Resolution | Duration | Size | Description |
| :--- | :--- | :---: | :---: | :---: | :--- |
| [`edgetrafficsim_demo.mp4`](./videos/edgetrafficsim_demo.mp4) | `h264` (`yuv420p`) | `1280×720` | `18.7 s` | `2.12 MB` | Interactive Playwright walkthrough: Login -> Overview -> Simulation (`nt2` bottleneck + A/B + 6-junction matrix + Light/Dark + `EN \| 中文`) |
| [`case_simulation_v3_rl_h264.mp4`](./videos/case_simulation_v3_rl_h264.mp4) | `h264` (`yuv420p`) | `1280×720` | `12.1 s` | `1.03 MB` | Headless SUMO + TraCI HeteroGNN-MARL rollout with red `nt2` bottleneck highlight & cyan CAV reroutes |

## 2. Screenshot Gallery (`docs/demos/images/`)

| Screenshot | View & Theme |
| :--- | :--- |
| [`01_login_en_light.png`](./images/01_login_en_light.png) | English Light Login Page with One-Click Sandbox Sign-In |
| [`02_overview_en_dark.png`](./images/02_overview_en_dark.png) | English Dark Platform Overview & Cross-Platform Host Status |
| [`03_simulation_en_dark.png`](./images/03_simulation_en_dark.png) | English Dark Traffic Micro-Simulation Workbench (`nt2` Bottleneck + Video Player) |
| [`04_simulation_en_light.png`](./images/04_simulation_en_light.png) | English Light Traffic Micro-Simulation Workbench (WCAG AA Contrast) |
| [`05_simulation_zh_dark.png`](./images/05_simulation_zh_dark.png) | Simplified Chinese (`zh-CN`) Localized Simulation Workbench |
| [`walkthrough_midpoint.jpg`](./images/walkthrough_midpoint.jpg) | Quantitative A/B Gain Card, 6-Junction Matrix & Chart.js Comparison |

## 3. Authentic TraCI Telemetry Samples (`docs/demos/data/`)

- [`sim_v3_decision_config_sample.json`](./data/sim_v3_decision_config_sample.json) — 4D experiment fingerprint (`demand_1.2`, `rl_heterognn`, `rl_dynamic`, `nt2`)
- [`sim_v3_step_metrics_sample.csv`](./data/sim_v3_step_metrics_sample.csv) — 25-column, 121-step TraCI telemetry (`nt1`–`nt6` phases & queues)
- [`sim_v3_decision_events_sample.json`](./data/sim_v3_decision_events_sample.json) — 220 autonomous rerouting & signal phase events
- [`sim_v3_summary_sample.json`](./data/sim_v3_summary_sample.json) — Full API summary & A/B baseline delta payload

## 4. Reproduce Locally

```bash
python edgetrafficsim.py web --demo --port 8000
python edgetrafficsim.py ab --profiles baseline,demand_1.2 --incident nt2 --seed 1000
```
