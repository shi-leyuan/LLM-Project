import json
from typing import Any, Dict
from core.config import RAG_CONFIG_PATH, settings


def default_rag_config() -> Dict[str, Any]:
    return {
        "chunk_strategy": settings.CHUNK_STRATEGY,
        "chunk_size": settings.CHUNK_SIZE,
        "chunk_overlap": settings.CHUNK_OVERLAP,
        "top_k": settings.TOP_K,
        "score_threshold": settings.SCORE_THRESHOLD,
        "auto_build_after_upload": settings.AUTO_BUILD_AFTER_UPLOAD,
        "allow_llm_without_context": settings.ALLOW_LLM_WITHOUT_CONTEXT,
        "ocr_enabled": settings.OCR_ENABLED,
        "ocr_lang": settings.OCR_LANG,
    }


def _ensure_config_file() -> None:
    RAG_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not RAG_CONFIG_PATH.exists():
        save_rag_config(default_rag_config())


def get_rag_config() -> Dict[str, Any]:
    _ensure_config_file()
    try:
        current = json.loads(RAG_CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        current = {}
    merged = default_rag_config()
    merged.update({k: v for k, v in current.items() if v is not None})
    return normalize_rag_config(merged)


def normalize_rag_config(config: Dict[str, Any]) -> Dict[str, Any]:
    data = default_rag_config()
    data.update(config or {})

    strategy = str(data.get("chunk_strategy", "recursive")).lower().strip()
    if strategy not in {"fixed", "recursive", "paragraph", "page"}:
        strategy = "recursive"

    chunk_size = int(data.get("chunk_size", settings.CHUNK_SIZE) or settings.CHUNK_SIZE)
    chunk_size = max(100, min(chunk_size, 5000))

    chunk_overlap = int(data.get("chunk_overlap", settings.CHUNK_OVERLAP) or 0)
    chunk_overlap = max(0, min(chunk_overlap, chunk_size - 1))

    top_k = int(data.get("top_k", settings.TOP_K) or settings.TOP_K)
    top_k = max(1, min(top_k, 50))

    score_threshold = float(data.get("score_threshold", settings.SCORE_THRESHOLD) or 0)
    # Scores below 0.55 have produced unrelated CSV rows for short, generic
    # Chinese queries.  Exact title/content matches are still retained by the
    # lexical fallback in retrieval_service.
    score_threshold = max(0.55, min(score_threshold, 1.0))

    return {
        "chunk_strategy": strategy,
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "top_k": top_k,
        "score_threshold": score_threshold,
        "auto_build_after_upload": bool(data.get("auto_build_after_upload", True)),
        "allow_llm_without_context": bool(data.get("allow_llm_without_context", True)),
        "ocr_enabled": bool(data.get("ocr_enabled", settings.OCR_ENABLED)),
        "ocr_lang": str(data.get("ocr_lang", settings.OCR_LANG) or settings.OCR_LANG),
    }


def save_rag_config(config: Dict[str, Any]) -> Dict[str, Any]:
    normalized = normalize_rag_config(config)
    RAG_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    RAG_CONFIG_PATH.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
    return normalized
