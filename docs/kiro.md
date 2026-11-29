# Kiro 2026 评审导航指南（`Skeleton Crew`）

[English](./kiro_en.md) | **简体中文**

## 1. Skeleton Crew 双应用结构说明

**EdgeTrafficSim** 严格遵循 **Kiroween 2026 `Skeleton Crew`** 规范：
- **核心骨架（`skeleton/`）**：提供统一认证（`auth.py`）、分层脱敏配置（`config.py`）、跨平台宿主机状态探针（`system_probe.py`）、双语词典校验（`i18n.py`）、仿真白名单与 A/B 对比契约（`sim_contract.py`）、确定性 2×3 沙盒引擎（`demo_engine.py`）与只读 MCP 服务（`mcp_server.py`）。
- **应用 1（`apps/traffic-sim-portal/`）**：聚焦保留 **登录页面**、**平台总览与状态** 与 **🚦 交通微观仿真控制** 的 Web 管控台。
- **应用 2（`apps/ab-benchmark-cli/`）**：基于同一 `skeleton/` 底座构建的无头 A/B 批量对比矩阵 CLI 与 HTML 评分报告工具。

## 2. EARS 需求 -> 属性 -> 测试追踪矩阵

| EARS 需求 | 设计不变式 | 自动化验证用例 |
| :--- | :--- | :--- |
| **R2.2**（递归配置脱敏） | Property 1 | `tests/test_properties.py::test_property_1_secret_redaction_boundary` |
| **R3.2**（路径穿越隔离） | Property 2 | `tests/test_properties.py::test_property_2_path_traversal_containment` |
| **R3.1, R3.3**（白名单与确定性） | Property 3 | `tests/test_properties.py::test_property_3_allowlist_and_determinism` |
| **R4.1**（瓶颈下 RL 协同优势） | Property 4 | `tests/test_properties.py::test_property_4_rl_dominance_under_bottleneck` |
| **R5.1**（双应用契约一致性） | Property 5 | `tests/test_properties.py::test_property_5_dual_app_contract_parity` |
| **R6.1**（中英双语键与占位符一致） | Property 6 | `tests/test_properties.py::test_property_6_bilingual_catalog_parity` |

## 3. 一键本地评审验证指令

```bash
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
python -X utf8 edgetrafficsim.py web --demo --port 8000
python -X utf8 edgetrafficsim.py ab --profiles baseline,demand_1.2 --incident nt2 --seed 1000
```
