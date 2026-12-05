
from __future__ import annotations
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent

def load_env(path: Path | str | None = None) -> list[str]:
    p = Path(path) if path else ROOT / ".env"
    loaded: list[str] = []
    try:
        lines = p.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return loaded
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded
