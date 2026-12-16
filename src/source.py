import json
from pathlib import Path
from typing import Iterator
from .contracts import validate_input

def load_email(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot load {path.name}: {exc}") from exc
    return validate_input(data)

def load_directory(directory: Path) -> Iterator[tuple[Path, dict]]:
    for path in sorted(directory.glob("*.json")):
        yield path, load_email(path)
