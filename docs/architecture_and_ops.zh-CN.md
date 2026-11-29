# 架构与运维指南

[English](./architecture_and_ops.md) | **简体中文**

## 1. 双运行模式（`--demo` 沙盒 vs `docker_sumo` 实机容器）

| 运行模式 | 触发方式 | 适用环境 | 核心能力 |
| :--- | :--- | :--- | :--- |
| **`demo_sandbox`** | `--demo` / `EDGETRAFFICSIM_DEMO=1` / 本地无 Docker 时自动回退 | Windows、macOS、Linux 与 CI | 确定性 2×3 路网仿真推演、预置真实 TraCI 回放与一键演示登录 |
| **`docker_sumo`** | 具备 `sumo-edge-simulation` 容器环境的 Linux/ARM64 节点 | 边缘计算部署节点 | 通过安全参数列表调用 `docker compose run --rm sumo render ...` 执行 SUMO/TraCI 闭环推理 |

## 2. 分层配置与安全规范

- 仓库内 `settings.json` 仅包含 RFC 5737 示例标识（`192.0.2.10`）；
- 本地部署凭据与主机覆盖请写入被 `.gitignore` 排除的 `settings.local.json` 或环境变量；
- 只读 MCP 诊断服务可通过 `python -X utf8 skeleton/mcp_server.py` 启动。
