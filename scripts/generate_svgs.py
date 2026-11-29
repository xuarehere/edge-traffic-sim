"""Programmatic zero-overlap SVG generator for EdgeTrafficSim README & Architecture Docs."""

from __future__ import annotations

from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "docs" / "assets"


def generate_hero_banner() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 340" width="1200" height="340" role="img" aria-label="EdgeTrafficSim Hero Banner">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#090e1a" />
      <stop offset="55%" stop-color="#0f172a" />
      <stop offset="100%" stop-color="#0c243c" />
    </linearGradient>
    <linearGradient id="accentGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38bdf8" />
      <stop offset="100%" stop-color="#34d399" />
    </linearGradient>
  </defs>

  <rect width="1200" height="340" rx="18" fill="url(#bgGrad)" />
  <rect x="16" y="16" width="1168" height="308" rx="14" fill="none" stroke="#1e293b" stroke-width="2" />

  <!-- Left Title Block -->
  <rect x="52" y="48" width="236" height="28" rx="14" fill="#064e3b" stroke="#10b981" stroke-width="1.2" />
  <text x="170" y="66" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" font-weight="700" fill="#6ee7b7">KIRO 2026 · SKELETON CREW</text>

  <text x="52" y="128" font-family="Segoe UI, Arial, sans-serif" font-size="48" font-weight="800" fill="#f8fafc">EdgeTrafficSim</text>
  <rect x="52" y="142" width="160" height="4" rx="2" fill="url(#accentGrad)" />

  <text x="52" y="182" font-family="Segoe UI, Arial, sans-serif" font-size="19" font-weight="600" fill="#cbd5e1">HeteroGNN-MARL Signal Control &amp; CAV Dynamic Rerouting</text>
  <text x="52" y="212" font-family="Segoe UI, Arial, sans-serif" font-size="14.5" fill="#94a3b8">One Reusable Portal Skeleton powering a Web Control Portal + Headless A/B Matrix CLI</text>

  <!-- Feature Pills -->
  <rect x="52" y="246" width="162" height="34" rx="8" fill="#131e32" stroke="#334155" />
  <text x="133" y="268" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="600" fill="#38bdf8">Zero-Docker --demo</text>

  <rect x="228" y="246" width="162" height="34" rx="8" fill="#131e32" stroke="#334155" />
  <text x="309" y="268" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="600" fill="#34d399">EN / zh-CN Toggle</text>

  <rect x="404" y="246" width="174" height="34" rx="8" fill="#131e32" stroke="#334155" />
  <text x="491" y="268" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="600" fill="#c084fc">Read-Only Kiro MCP</text>

  <!-- Right 2x3 Interactive Grid Illustration -->
  <rect x="740" y="48" width="408" height="244" rx="14" fill="#060b16" stroke="#1e293b" stroke-width="1.8" />
  <text x="944" y="78" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#38bdf8">2x3 GRID · nt1..nt6 BOTTLENECK DETOUR</text>

  <!-- Roads -->
  <line x1="780" y1="138" x2="1108" y2="138" stroke="#334155" stroke-width="8" stroke-linecap="round" />
  <line x1="780" y1="218" x2="1108" y2="218" stroke="#334155" stroke-width="8" stroke-linecap="round" />
  <line x1="844" y1="104" x2="844" y2="254" stroke="#334155" stroke-width="8" stroke-linecap="round" />
  <line x1="944" y1="104" x2="944" y2="254" stroke="#334155" stroke-width="8" stroke-linecap="round" />
  <line x1="1044" y1="104" x2="1044" y2="254" stroke="#334155" stroke-width="8" stroke-linecap="round" />

  <!-- Green Dynamic Detour Path avoiding nt2 -->
  <path d="M 786 138 L 844 138 L 844 218 L 1044 218 L 1044 138 L 1102 138" fill="none" stroke="#10b981" stroke-width="3.5" stroke-dasharray="7,4" />

  <!-- 6 Junction Nodes -->
  <g font-family="Consolas, monospace" font-size="11" font-weight="700">
    <rect x="832" y="126" width="24" height="24" rx="5" fill="#0f172a" stroke="#10b981" stroke-width="2" />
    <text x="844" y="118" text-anchor="middle" fill="#cbd5e1">nt1</text>

    <rect x="932" y="126" width="24" height="24" rx="5" fill="#450a0a" stroke="#ef4444" stroke-width="2.2" />
    <text x="944" y="118" text-anchor="middle" fill="#fca5a5">nt2 !</text>

    <rect x="1032" y="126" width="24" height="24" rx="5" fill="#0f172a" stroke="#10b981" stroke-width="2" />
    <text x="1044" y="118" text-anchor="middle" fill="#cbd5e1">nt3</text>

    <rect x="832" y="206" width="24" height="24" rx="5" fill="#0f172a" stroke="#38bdf8" stroke-width="2" />
    <text x="844" y="248" text-anchor="middle" fill="#cbd5e1">nt4</text>

    <rect x="932" y="206" width="24" height="24" rx="5" fill="#0f172a" stroke="#10b981" stroke-width="2" />
    <text x="944" y="248" text-anchor="middle" fill="#cbd5e1">nt5</text>

    <rect x="1032" y="206" width="24" height="24" rx="5" fill="#0f172a" stroke="#38bdf8" stroke-width="2" />
    <text x="1044" y="248" text-anchor="middle" fill="#cbd5e1">nt6</text>
  </g>

  <text x="944" y="278" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" font-weight="600" fill="#34d399">+14.9% Throughput · -62.5% Wait Delay · 891 CAV Detours</text>
</svg>
"""


def generate_architecture_svg() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 620" width="1120" height="620" role="img" aria-label="EdgeTrafficSim Architecture Diagram">
  <defs>
    <marker id="arrowBlue" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
      <path d="M0,0 L8,4 L0,8 Z" fill="#38bdf8" />
    </marker>
    <marker id="arrowGreen" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
      <path d="M0,0 L8,4 L0,8 Z" fill="#10b981" />
    </marker>
  </defs>

  <rect width="1120" height="620" rx="16" fill="#0b1120" />
  <text x="560" y="40" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="22" font-weight="800" fill="#f8fafc">EdgeTrafficSim — Skeleton Crew Dual-App Architecture</text>
  <text x="560" y="64" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" fill="#94a3b8">Shared Core Skeleton powering Two Independent Applications + Optional ARM64/Docker SUMO Engine</text>

  <!-- Core Skeleton Layer -->
  <rect x="60" y="96" width="1000" height="156" rx="12" fill="#131e32" stroke="#38bdf8" stroke-width="1.8" />
  <text x="84" y="124" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" fill="#38bdf8">Core Skeleton Foundation — skeleton/ (edge_portal_core)</text>

  <rect x="84" y="142" width="176" height="88" rx="8" fill="#0f172a" stroke="#334155" />
  <text x="172" y="168" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#f8fafc">auth.py &amp; config.py</text>
  <text x="172" y="190" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">Cookie/Bearer Auth</text>
  <text x="172" y="208" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">*.local.json + Redaction</text>

  <rect x="278" y="142" width="176" height="88" rx="8" fill="#0f172a" stroke="#334155" />
  <text x="366" y="168" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#f8fafc">system_probe.py</text>
  <text x="366" y="190" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">Win / macOS / Linux</text>
  <text x="366" y="208" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">CPU, RAM &amp; Disk Probe</text>

  <rect x="472" y="142" width="176" height="88" rx="8" fill="#0f172a" stroke="#334155" />
  <text x="560" y="168" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#f8fafc">sim_contract.py</text>
  <text x="560" y="190" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">14 Profiles · Allowlists</text>
  <text x="560" y="208" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">A/B Diff &amp; Traversal Guard</text>

  <rect x="666" y="142" width="176" height="88" rx="8" fill="#0f172a" stroke="#334155" />
  <text x="754" y="168" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#f8fafc">demo_engine.py</text>
  <text x="754" y="190" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">2x3 Grid Sandbox</text>
  <text x="754" y="208" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">121-Step CSV + Events</text>

  <rect x="860" y="142" width="176" height="88" rx="8" fill="#0f172a" stroke="#334155" />
  <text x="948" y="168" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#f8fafc">mcp_server.py</text>
  <text x="948" y="190" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">Pure Stdlib JSON-RPC</text>
  <text x="948" y="208" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="#94a3b8">Strictly Read-Only Tools</text>

  <!-- Connectors from Skeleton to Two Apps -->
  <line x1="300" y1="252" x2="300" y2="306" stroke="#38bdf8" stroke-width="2.4" marker-end="url(#arrowBlue)" />
  <line x1="820" y1="252" x2="820" y2="306" stroke="#10b981" stroke-width="2.4" marker-end="url(#arrowGreen)" />

  <!-- App 1 -->
  <rect x="60" y="314" width="480" height="148" rx="12" fill="#131e32" stroke="#10b981" stroke-width="1.8" />
  <text x="84" y="344" font-family="Segoe UI, Arial, sans-serif" font-size="15.5" font-weight="700" fill="#34d399">App 1: Web Control Portal (apps/traffic-sim-portal/)</text>
  <text x="84" y="370" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" fill="#cbd5e1">1. Login &amp; One-Click Sandbox Sign-In (/login)</text>
  <text x="84" y="394" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" fill="#cbd5e1">2. Platform Overview &amp; Host Telemetry (tab-overview)</text>
  <text x="84" y="418" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" fill="#cbd5e1">3. Traffic Micro-Simulation Control (nt1..nt6 + A/B + Charts)</text>
  <text x="84" y="444" font-family="Consolas, monospace" font-size="11.5" fill="#94a3b8">EN | 中文 Toggle · WCAG AA Light/Dark · H.264 Playback</text>

  <!-- App 2 -->
  <rect x="580" y="314" width="480" height="148" rx="12" fill="#131e32" stroke="#a855f7" stroke-width="1.8" />
  <text x="604" y="344" font-family="Segoe UI, Arial, sans-serif" font-size="15.5" font-weight="700" fill="#c084fc">App 2: Headless A/B Matrix CLI (apps/ab-benchmark-cli/)</text>
  <text x="604" y="370" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" fill="#cbd5e1">• Multi-Policy Sweep: Fixed-Time vs Max-Pressure vs HeteroGNN</text>
  <text x="604" y="394" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" fill="#cbd5e1">• Automated Bottleneck &amp; CAV Penetration Matrix</text>
  <text x="604" y="418" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" fill="#cbd5e1">• Exports: ab_matrix.json · ab_matrix.csv · ab_scorecard.html</text>
  <text x="604" y="444" font-family="Consolas, monospace" font-size="11.5" fill="#94a3b8">python edgetrafficsim.py ab --profiles baseline,demand_1.2</text>

  <!-- Runtime / Kiro Layer -->
  <line x1="300" y1="462" x2="300" y2="506" stroke="#38bdf8" stroke-width="2" marker-end="url(#arrowBlue)" />
  <line x1="820" y1="462" x2="820" y2="506" stroke="#10b981" stroke-width="2" marker-end="url(#arrowGreen)" />

  <rect x="60" y="512" width="480" height="76" rx="10" fill="#0f172a" stroke="#334155" />
  <text x="300" y="542" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="700" fill="#f8fafc">SUMO + HeteroGNN-MARL Engine (sumo-edge-simulation/)</text>
  <text x="300" y="566" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" fill="#94a3b8">Docker Compose TraCI Closed-Loop on Linux/ARM64 OR Cross-Platform --demo Sandbox</text>

  <rect x="580" y="512" width="480" height="76" rx="10" fill="#0f172a" stroke="#334155" />
  <text x="820" y="542" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="700" fill="#f8fafc">Kiro 2026 Non-Intrusive Harness (.kiro/ &amp; kiro-power/)</text>
  <text x="820" y="566" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" fill="#94a3b8">EARS Specs · Property 1..6 Proofs · Steering · Hooks · Read-Only Auditor Agent</text>
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "hero-banner.svg").write_text(generate_hero_banner(), encoding="utf-8")
    (ASSETS_DIR / "architecture.svg").write_text(generate_architecture_svg(), encoding="utf-8")
    print(f"Generated SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
