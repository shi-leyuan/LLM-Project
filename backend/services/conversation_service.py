"""Persistent, bounded server-side memory for chat conversations."""

import json
import re
import uuid
from datetime import datetime
from threading import RLock
from typing import Any, Dict, List

from core.config import CONVERSATIONS_PATH, settings


_LOCK = RLock()
_VALID_ROLES = {"user", "assistant"}
_FOLLOW_UP_PREFIXES = (
    "它",
    "这",
    "那",
    "上述",
    "上面",
    "前面",
    "继续",
    "具体",
    "其中",
    "这个",
    "该",
)


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def create_conversation_id(value: str | None = None) -> str:
    """Use client-provided UUIDs when valid, otherwise create a safe ID."""
    if value:
        try:
            return str(uuid.UUID(str(value)))
        except (TypeError, ValueError, AttributeError):
            pass
    return str(uuid.uuid4())


def _ensure_store() -> None:
    CONVERSATIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not CONVERSATIONS_PATH.exists():
        CONVERSATIONS_PATH.write_text("{}", encoding="utf-8")


def _load() -> Dict[str, Dict[str, Any]]:
    _ensure_store()
    try:
        data = json.loads(CONVERSATIONS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = {}
    return data if isinstance(data, dict) else {}


def _save(data: Dict[str, Dict[str, Any]]) -> None:
    _ensure_store()
    temporary_path = CONVERSATIONS_PATH.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_path.replace(CONVERSATIONS_PATH)


def _clean_history(messages: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    max_messages = max(2, settings.CHAT_MEMORY_TURNS * 2)
    max_chars = max(1000, settings.CHAT_MEMORY_MAX_CHARS)
    selected: List[Dict[str, str]] = []
    used_chars = 0

    for item in reversed(messages):
        role = item.get("role")
        content = str(item.get("content", "") or "").strip()
        if role not in _VALID_ROLES or not content:
            continue
        if used_chars + len(content) > max_chars and selected:
            break
        selected.append({"role": role, "content": content[-max_chars:]})
        used_chars += len(content)
        if len(selected) >= max_messages:
            break

    return list(reversed(selected))


def get_history(conversation_id: str) -> List[Dict[str, str]]:
    with _LOCK:
        conversation = _load().get(conversation_id, {})
        messages = conversation.get("messages", [])
        return _clean_history(messages if isinstance(messages, list) else [])


def append_turn(conversation_id: str, question: str, answer: str) -> int:
    """Persist one successful user/assistant turn and return its message count."""
    with _LOCK:
        data = _load()
        timestamp = _now()
        conversation = data.setdefault(
            conversation_id,
            {
                "conversation_id": conversation_id,
                "created_at": timestamp,
                "updated_at": timestamp,
                "messages": [],
            },
        )
        messages = conversation.setdefault("messages", [])
        messages.extend(
            [
                {"role": "user", "content": question.strip(), "created_at": timestamp},
                {"role": "assistant", "content": answer.strip(), "created_at": timestamp},
            ]
        )
        max_stored = max(2, settings.CHAT_HISTORY_MAX_MESSAGES)
        conversation["messages"] = messages[-max_stored:]
        conversation["updated_at"] = timestamp
        _save(data)
        return len(conversation["messages"])


def delete_conversation(conversation_id: str) -> bool:
    with _LOCK:
        data = _load()
        existed = data.pop(conversation_id, None) is not None
        if existed:
            _save(data)
        return existed


def build_retrieval_query(question: str, history: List[Dict[str, str]]) -> str:
    """Give short follow-up questions enough context for document retrieval."""
    current = question.strip()
    compact = re.sub(r"\s+", "", current)
    is_follow_up = len(compact) <= 16 or compact.startswith(_FOLLOW_UP_PREFIXES)
    if not is_follow_up:
        return current

    previous_question = next(
        (item["content"] for item in reversed(history) if item.get("role") == "user"),
        "",
    )
    if not previous_question:
        return current
    return f"前一轮问题：{previous_question}\n当前追问：{current}"
