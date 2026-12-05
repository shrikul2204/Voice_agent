# agent/profile.py
import os
from pathlib import Path

import yaml

BUSINESSES_DIR = Path(__file__).resolve().parent.parent / "businesses"
REQUIRED = ("name", "type", "hours", "slot_minutes", "services")


def load_profile(name: str | None = None) -> dict:
    name = name or os.getenv("BUSINESS", "glow_clinic")
    folder = BUSINESSES_DIR / name
    with open(folder / "profile.yaml", encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    missing = [k for k in REQUIRED if k not in profile]
    if missing:
        raise ValueError(f"profile '{name}' is missing: {', '.join(missing)}")
    profile["id"] = name
    profile["kb_dir"] = folder / "kb"
    return profile