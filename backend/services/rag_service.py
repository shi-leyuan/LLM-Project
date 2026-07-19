from typing import Dict, Any, List

from core.config import settings
from services.embedding_provider import embed_texts
from services.vector_store import get_vector_store
from services.llm_provider import LLMProvider
from services.rag_config_service import get_rag_config
from services.retrieval_service import rerank_and_filter_results
from services.conversation_service import (
    append_turn,
    build_retrieval_query,
    create_conversation_id,
    get_history,
)
from services.transit_intent_service import (
    detect_transit_intent,
    detect_travel_follow_up,
)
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
    # Fetch a wider candidate set so an exact title/content match can be ranked
    # ahead of loosely related vector neighbours.
    candidate_count = min(max(top_k * 5, 20), vector_store.count())
    candidates = vector_store.search(query_embedding, top_k=candidate_count)
    return rerank_and_filter_results(
        question,
        candidates,
        top_k=top_k,
        score_threshold=threshold,
    )


def _structured_query_evaluation() -> Dict[str, Any]:
    """Return the product-defined full score for deterministic SQL answers."""
    return {
        "faithfulness": 1.0,
        "answer_relevance": 1.0,
        "context_precision": 1.0,
        "context_recall": 1.0,
        "explanation": "本轮回答由公交结构化数据库直接查询生成，按系统规则评分为 100 分。",
    }


def ask_question(
    question: str,
    top_k: int | None = None,
    conversation_id: str | None = None,
) -> Dict[str, Any]:
    conversation_id = create_conversation_id(conversation_id)
    history = get_history(conversation_id)

    def finish(response: Dict[str, Any]) -> Dict[str, Any]:
        response["conversation_id"] = conversation_id
        response["history_message_count"] = append_turn(
            conversation_id,
            question,
            response.get("answer", ""),
        )
        return response

    # 1. 优先判断是否为公交结构化查询
    transit_intent = detect_transit_intent(question)
    if transit_intent.get("intent") == "unknown":
        # “大概需要多久”等短追问不带起终点；仅在上一条用户消息本身
        # 是公交行程问题时继承参数，避免误走普通 RAG 并触发失真的评估。
        transit_intent = detect_travel_follow_up(question, history) or transit_intent

    if transit_intent.get("intent") == "line_stops":
        line_no = transit_intent.get("line_no")
        direction = transit_intent.get("direction")

        result = get_line_stops(line_no=line_no, direction=direction)
        answer = format_line_stops_answer(result)

        return finish({
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": "transit_sql",
            "model": "SQLite + bus_stops",
            "answer_mode": "transit_sql_line_stops",
            "message": "检索成功。",
            "evaluation": _structured_query_evaluation(),
        })
    
    if transit_intent.get("intent") in {"travel_time", "route_plan"}:
        origin = transit_intent.get("origin")
        destination = transit_intent.get("destination")

        result = estimate_transit_travel(origin=origin, destination=destination)
        answer = format_travel_answer(result)

        return finish({
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": "transit_sql",
            "model": "SQLite + bus_stops + ride_records",
            "answer_mode": f"transit_sql_{transit_intent.get('intent')}",
            "message": "检索成功。",
            "evaluation": _structured_query_evaluation(),
        })
    
    # 2. 其他问题继续走原来的 RAG 流程
    config = get_rag_config()
    top_k = _normalize_top_k(top_k)
    vector_store = get_vector_store()
    llm = LLMProvider()

    vector_count = vector_store.count()
    allow_plain = bool(config.get("allow_llm_without_context", True))

    if vector_count == 0:
        if not allow_plain:
            return finish({
                "question": question,
                "answer": "当前知识库为空，请先上传文件并构建向量库。",
                "sources": [],
                "llm_mode": settings.LLM_MODE,
                "model": llm.model_name(),
                "answer_mode": "empty_knowledge_base",
                "message": "当前配置禁止在无知识库上下文时使用大模型自身知识回答。",
                "evaluation": None,
            })
        answer = llm.generate(question, [], history)
        return finish({
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": settings.LLM_MODE,
            "model": llm.model_name(),
            "answer_mode": "llm_only",
            "message": "当前没有上传文件或知识库为空，本次回答由大模型基于自身知识生成。",
            "evaluation": None,
        })

    retrieval_query = build_retrieval_query(question, history)
    contexts = search(retrieval_query, top_k=top_k)
    if not contexts:
        if not allow_plain:
            return finish({
                "question": question,
                "answer": "已上传资料中未检索到足够相关的内容。",
                "sources": [],
                "llm_mode": settings.LLM_MODE,
                "model": llm.model_name(),
                "answer_mode": "no_hit",
                "message": "当前配置禁止在无检索上下文时使用大模型自身知识回答。",
                "evaluation": None,
            })
        answer = llm.generate(question, [], history)
        return finish({
            "question": question,
            "answer": answer,
            "sources": [],
            "llm_mode": settings.LLM_MODE,
            "model": llm.model_name(),
            "answer_mode": "llm_only_no_hit",
            "message": "知识库中没有检索到足够相关的内容，本次回答由大模型基于自身知识生成。",
            "evaluation": None,
        })

    answer = llm.generate(question, contexts, history)

    # 仅对真正使用检索上下文的 RAG 回答进行质量评估。
    from services.evaluation_service import evaluate_qa

    evaluation = None
    try:
        evaluation = evaluate_qa(question, answer, contexts, history=history)
    except Exception as exc:
        # 评估失败不能影响主问答流程。
        print(f"RAG 评估失败: {exc}")

    return finish({
        "question": question,
        "answer": answer,
        "sources": contexts,
        "llm_mode": settings.LLM_MODE,
        "model": llm.model_name(),
        "answer_mode": "rag",
        "message": "本次回答已结合上传文件中的相关内容进行 RAG 增强。",
        "evaluation": evaluation,
    })
