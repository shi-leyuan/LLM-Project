from typing import Dict, Any, List

from core.config import settings
from services.embedding_provider import embed_texts
from services.vector_store import get_vector_store
from services.llm_provider import LLMProvider
from services.rag_config_service import get_rag_config
from services.transit_intent_service import detect_transit_intent
from services.transit_query_service import get_line_stops, format_line_stops_answer
from services.transit_travel_service import estimate_transit_travel, format_travel_answer

def _normalize_top_k(top_k: int | None) -> int:
    config = get_rag_config()
    if top_k is None:
        return int(config.get("top_k", settings.TOP_K))
    return max(1, min(int(top_k), 50))


def search(question: str, top_k: int | None = None) -> List[Dict[str, Any]]:
    config = get_rag_config()
    top_k = _normalize_top_k(top_k)
    threshold = float(config.get("score_threshold", settings.SCORE_THRESHOLD))

    vector_store = get_vector_store()
    if vector_store.count() == 0:
        return []

    query_embedding = embed_texts([question])[0]
    results = vector_store.search(query_embedding, top_k=top_k)
    return [item for item in results if float(item.get("score", 0)) >= threshold]


def ask_question(question: str, top_k: int | None = None) -> Dict[str, Any]:
    # 1. 优先判断是否为公交结构化查询
    transit_intent = detect_transit_intent(question)

    if transit_intent.get("intent") == "line_stops":
        line_no = transit_intent.get("line_no")
        direction = transit_intent.get("direction")

        result = get_line_stops(line_no=line_no, direction=direction)
        answer = format_line_stops_answer(result)

        return {
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": "transit_sql",
            "model": "SQLite + bus_stops",
            "answer_mode": "transit_sql_line_stops",
            "message": "本次回答来自公交结构化数据库 bus_stops 表，不使用向量检索。",
        }
    
    if transit_intent.get("intent") in {"travel_time", "route_plan"}:
        origin = transit_intent.get("origin")
        destination = transit_intent.get("destination")

        result = estimate_transit_travel(origin=origin, destination=destination)
        answer = format_travel_answer(result)

        return {
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": "transit_sql",
            "model": "SQLite + bus_stops + ride_records",
            "answer_mode": f"transit_sql_{transit_intent.get('intent')}",
            "message": "本次回答来自公交结构化数据库，不使用向量检索。",
        }
    
    # 2. 其他问题继续走原来的 RAG 流程
    config = get_rag_config()
    top_k = _normalize_top_k(top_k)
    vector_store = get_vector_store()
    llm = LLMProvider()

    vector_count = vector_store.count()
    allow_plain = bool(config.get("allow_llm_without_context", True))

    if vector_count == 0:
        if not allow_plain:
            return {
                "question": question,
                "answer": "当前知识库为空，请先上传文件并构建向量库。",
                "sources": [],
                "llm_mode": settings.LLM_MODE,
                "model": llm.model_name(),
                "answer_mode": "empty_knowledge_base",
                "message": "当前配置禁止在无知识库上下文时使用大模型自身知识回答。",
            }
        answer = llm.generate(question, [])
        return {
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": settings.LLM_MODE,
            "model": llm.model_name(),
            "answer_mode": "llm_only",
            "message": "当前没有上传文件或知识库为空，本次回答由大模型基于自身知识生成。",
        }

    contexts = search(question, top_k=top_k)
    if not contexts:
        if not allow_plain:
            return {
                "question": question,
                "answer": "已上传资料中未检索到足够相关的内容。",
                "sources": [],
                "llm_mode": settings.LLM_MODE,
                "model": llm.model_name(),
                "answer_mode": "no_hit",
                "message": "当前配置禁止在无检索上下文时使用大模型自身知识回答。",
            }
        answer = llm.generate(question, [])
        return {
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": settings.LLM_MODE,
            "model": llm.model_name(),
            "answer_mode": "llm_only_no_hit",
            "message": "知识库中没有检索到足够相关的内容，本次回答由大模型基于自身知识生成。",
        }

    answer = llm.generate(question, contexts)
    return {
        "question": question,
        "answer": answer,
        "sources": contexts,
        "llm_mode": settings.LLM_MODE,
        "model": llm.model_name(),
        "answer_mode": "rag",
        "message": "本次回答已结合上传文件中的相关内容进行 RAG 增强。",
    }
