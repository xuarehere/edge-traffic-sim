"""Bilingual i18n catalog loader and key/placeholder parity validator."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")


def load_catalog(path: Path) -> Dict[str, str]:
    """Load a flat string-to-string i18n JSON catalog."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"i18n catalog must be a JSON object: {path}")
    return {str(k): str(v) for k, v in raw.items()}


def extract_placeholders(text: str) -> Set[str]:
    """Extract {placeholder} names from a translated message string."""
    return set(PLACEHOLDER_RE.findall(text))


def check_catalog_parity(en_path: Path, zh_path: Path) -> Tuple[bool, List[str]]:
    """Verify exact key equality and {placeholder} equality between EN and zh-CN catalogs."""
    en_map = load_catalog(en_path)
    zh_map = load_catalog(zh_path)
    errors: List[str] = []

    en_keys = set(en_map.keys())
    zh_keys = set(zh_map.keys())

    missing_in_zh = sorted(en_keys - zh_keys)
    extra_in_zh = sorted(zh_keys - en_keys)
    if missing_in_zh:
        errors.append(f"Keys missing in {zh_path.name}: {missing_in_zh}")
    if extra_in_zh:
        errors.append(f"Extra keys in {zh_path.name}: {extra_in_zh}")

    for key in sorted(en_keys & zh_keys):
        en_ph = extract_placeholders(en_map[key])
        zh_ph = extract_placeholders(zh_map[key])
        if en_ph != zh_ph:
            errors.append(f"Placeholder mismatch for '{key}': en={sorted(en_ph)} vs zh={sorted(zh_ph)}")

    return len(errors) == 0, errors
