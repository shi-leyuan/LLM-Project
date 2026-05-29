import json
from pathlib import Path
from typing import Dict, List
from core.config import FILES_META_PATH


def _ensure_file() -> None:
    FILES_META_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not FILES_META_PATH.exists():
        FILES_META_PATH.write_text("{}", encoding="utf-8")


def load_files() -> Dict[str, dict]:
    _ensure_file()
    try:
        return json.loads(FILES_META_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save_files(data: Dict[str, dict]) -> None:
    _ensure_file()
    FILES_META_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def upsert_file(file_id: str, meta: dict) -> None:
    data = load_files()
    data[file_id] = meta
    save_files(data)


def delete_file(file_id: str) -> None:
    data = load_files()
    data.pop(file_id, None)
    save_files(data)


def list_files() -> List[dict]:
    data = load_files()
    return sorted(data.values(), key=lambda x: x.get("uploaded_at", ""), reverse=True)
