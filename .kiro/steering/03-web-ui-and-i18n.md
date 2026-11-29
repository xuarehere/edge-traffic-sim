---
inclusion: fileMatch
fileMatchPattern: "apps/traffic-sim-portal/static/**"
---

# Web UI Localization & WCAG Contrast Rules

1. Default all visible UI text and HTML titles to clear English (`en.json`).
2. Keep `en.json` and `zh-CN.json` keys and `{placeholder}` variables 100% synchronized.
3. Define all surface, text, border, and badge colors via CSS custom properties with Light & Dark WCAG AA contrast (`>= 4.5:1`) and zero horizontal overflow at `1280px` and `390px`.
