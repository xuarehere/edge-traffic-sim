<div align="center">

![EdgeTrafficSim Hero Banner](./docs/assets/hero-banner.svg)

# EdgeTrafficSim

**面向 HeteroGNN-MARL 智能信控与网联车微观仿真的 Skeleton Crew 双应用开源套件**

[![Version](https://img.shields.io/badge/version-1.0.0-0284c7.svg)](./CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-38bdf8.svg)](./pyproject.toml)
[![Kiroween 2026: Skeleton Crew](https://img.shields.io/badge/Kiroween%202026-Skeleton%20Crew-7c3aed.svg)](./docs/kiro.md)
[![Language: EN / 中文](https://img.shields.io/badge/i18n-EN%20%7C%20%E4%B8%AD%E6%96%87-f59e0b.svg)](./README.md)

[English](./README.md) | **简体中文** · [快速开始](./QUICKSTART.zh-CN.md) · [Kiro 评审指南](./docs/kiro.md) · [演示与媒体库](./docs/demos/README.md)

</div>

---

## 项目简介

当城市局部交叉口突发限速或事故瓶颈时，传统静态路径车辆与定周期信号灯极易引发跨路口死锁。**EdgeTrafficSim** 提炼了轻量可扩展的 **边缘管控底座骨架（`skeleton/`）**，并在同一底座上驱动**两个独立应用**：

1. **应用 1 — Web 管控平台（`apps/traffic-sim-portal/`）**：聚焦保留 **平台登录认证**、**平台总览与状态**、**🚦 交通微观仿真控制** 三大核心能力，覆盖 `2×3` 六信号灯路网（`nt1`–`nt6`）交互式瓶颈注入、A/B 策略定量对比、121 步 TraCI 时空遥测、视频联动 6 路口相位矩阵与 H.264 动态回放。
2. **应用 2 — 无头 A/B 策略与灵敏度矩阵 CLI（`apps/ab-benchmark-cli/`）**：基于同一 `skeleton/` 契约批量执行多工况对比（`fixed_time` vs `max_pressure` vs `rl_heterognn + rl_dynamic`），导出 JSON、UTF-8-SIG CSV 与明暗双主题 HTML 评估报告。

> **零门槛体验（免 Docker）**：支持在 **Windows / macOS / Linux** 本地直接启动 `--demo` 跨平台沙盒模式，30 秒内即可体验完整登录、平台状态监测与交互式交通微观仿真闭环。

---

## 30 秒快速体验（`--demo` 沙盒模式）

```bash
git clone https://github.com/xuarehere/edge-traffic-sim.git
cd edge-traffic-sim
pip install fastapi uvicorn pydantic httpx

# 启动应用 1（Web 管控平台）跨平台沙盒模式：
python edgetrafficsim.py web --demo --port 8000
```

浏览器打开 **`http://127.0.0.1:8000/login`**，点击 **`⚡ 一键沙盒演示登录`**（或输入 `admin` / `admin123`）即可进入控制台，顶部支持 **`EN | 中文`** 与 **`🌙 / ☀️`** 一键实时切换。

### 运行应用 2（无头 A/B 批量评测 CLI）

```bash
python edgetrafficsim.py ab --profiles baseline,demand_1.2 --incident nt2 --seed 1000
```

自动生成 `ab_matrix.json`、`ab_matrix.csv` 与 `ab_scorecard.html`。

---

## 系统架构（`Skeleton Crew` 双应用结构）

![EdgeTrafficSim Architecture](./docs/assets/architecture.svg)

---

## 实测 A/B 对比增益（`demand_1.2` + `nt2` 瓶颈工况）

| 核心评估指标 | 传统定周期 + 静态路径 (`sim_234501`) | HeteroGNN-MARL + 动态绕行 (`sim_234753`) | 实测增益 |
| :--- | :---: | :---: | :---: |
| **全网通行吞吐量** | `281 辆` | **`323 辆`** | **`+42 辆 (+14.9%)`** |
| **平均排队等待延误** | `30.38 s` | **`11.38 s`** | **`-19.00 s (-62.5%)`** |
| **路网平均行驶车速** | `4.08 m/s` | **`4.82 m/s`** | **`+0.74 m/s (+18.1%)`** |
| **平均行程时间** | `259.7 s` | **`246.6 s`** | **`-13.1 s (-5.0%)`** |
| **CAV 自主避堵绕行** | `0 车次` | **`891 车次`** | **`+891 车次`** |
| **路径可预测准确率** | `55.0%` | **`65.2%`** | **`+10.2%`** |

---

## 文档导航

- [快速开始](./QUICKSTART.zh-CN.md) ([English Quickstart](./QUICKSTART.md))
- [文档总览](./docs/README.md)
- [架构与运维指南](./docs/architecture_and_ops.zh-CN.md) ([English](./docs/architecture_and_ops.md))
- [Kiro 评审导航](./docs/kiro.md) ([English Judge Guide](./docs/kiro_en.md))
- [演示视频与图库](./docs/demos/README.md)
