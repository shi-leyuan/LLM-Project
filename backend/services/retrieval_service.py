"""Shared helpers for preparing and validating RAG retrieval results."""

import re
from pathlib import Path
from typing import Any, Dict, Iterable, List


def build_embedding_text(chunk: Dict[str, Any]) -> str:
    """Add source-title context without changing the text displayed to users."""
    file_name = str(chunk.get("file_name", "") or "")
    title = Path(file_name).stem.replace("_", " ").strip()
    text = str(chunk.get("text", "") or "").strip()

    if not title:
        return text
    if not text:
        return f"文档标题：{title}"
    return f"文档标题：{title}\n文档内容：{text}"


def _compact_text(value: str) -> str:
    return re.sub(r"\s+", "", value or "").lower()


def keyword_match_score(question: str, item: Dict[str, Any]) -> float:
    """Return a lightweight lexical relevance score for Chinese and mixed queries."""
    query = _compact_text(question)
    if len(query) < 2:
        return 0.0

    source = _compact_text(
        f"{item.get('file_name', '')}\n{item.get('text', '')}"
    )
    if query in source:
        return 1.0

    query_grams = {query[index : index + 2] for index in range(len(query) - 1)}
    if not query_grams:
        return 0.0

    matched = sum(gram in source for gram in query_grams)
    return matched / len(query_grams)


def rerank_and_filter_results(
    question: str,
    candidates: Iterable[Dict[str, Any]],
    *,
    top_k: int,
    score_threshold: float,
) -> List[Dict[str, Any]]:
    """Prefer lexical title/content matches and remove weak semantic false positives."""
    ranked = []

    for item in candidates:
        semantic_score = float(item.get("score", 0.0) or 0.0)
        keyword_score = keyword_match_score(question, item)

        # Exact keyword matches are useful even when the embedding score is low,
        # especially when the user searches by a document title.
        if semantic_score < score_threshold and keyword_score < 1.0:
            continue

        result = dict(item)
        result["keyword_score"] = round(keyword_score, 4)
        result["retrieval_score"] = round(
            semantic_score * 0.9 + keyword_score * 0.1,
            6,
        )
        ranked.append(result)

    ranked.sort(
        key=lambda item: (
            item["keyword_score"] >= 1.0,
            item["retrieval_score"],
            item["score"],
        ),
        reverse=True,
    )
    return ranked[:top_k]
