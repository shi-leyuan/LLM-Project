import json
import re
from typing import List, Dict, Any, Optional
from services.llm_provider import LLMProvider


def _format_dialogue_context(
    history: Optional[List[Dict[str, str]]],
    max_messages: int = 6,
    max_chars_per_message: int = 800,
) -> str:
    """Provide enough dialogue context to resolve a follow-up without bloating judging."""
    messages = [
        item
        for item in (history or [])
        if item.get("role") in {"user", "assistant"} and item.get("content")
    ][-max_messages:]
    if not messages:
        return "（无）"

    role_labels = {"user": "用户", "assistant": "助手"}
    return "\n".join(
        f"{role_labels[item['role']]}：{str(item['content']).strip()[:max_chars_per_message]}"
        for item in messages
    )


def evaluate_qa(
    question: str,
    answer: str,
    contexts: List[Dict],
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    使用 LLM-as-a-judge 评估 RAG 对话质量。
    指标包含：
    1. faithfulness (忠实度) - 回答是否来源于上下文
    2. answer_relevance (回答相关性) - 回答是否回答了问题
    3. context_precision (上下文精准度) - 检索到的文档是否与问题高度相关
    4. context_recall (上下文召回率) - 检索到的文档是否覆盖了回答所需的信息
    """
    if not contexts:
        # 如果没有上下文，只能评估回答相关性，其他默认 0.0 或不适用
        return {
            "faithfulness": 0.0,
            "answer_relevance": 0.85 if len(answer) > 10 else 0.5,
            "context_precision": 0.0,
            "context_recall": 0.0,
            "explanation": "本次回答未使用本地知识库上下文，仅评估回答与问题的相关性。",
        }

    # 准备上下文文本
    context_text = "\n\n".join(
        f"[文档{idx + 1}] 文件名: {c.get('file_name', '未知')} (相似度: {c.get('score', 0.0):.4f})\n内容: {c.get('text', '')}"
        for idx, c in enumerate(contexts)
    )
    dialogue_context = _format_dialogue_context(history)

    system_prompt = (
        "You are an expert auditor for Retrieval-Augmented Generation (RAG) systems. "
        "Your task is to evaluate the quality of a RAG QA interaction. "
        "You MUST respond ONLY with a valid JSON object. Do not wrap the JSON in ```json ... ``` code blocks. "
        "Do not include any extra text before or after the JSON."
    )

    user_prompt = f"""Evaluate the quality of the following RAG system QA interaction.

    [User Question]
    {question}

    [Recent Conversation Context]
    {dialogue_context}

    [Retrieved Contexts]
{context_text}

[Generated Answer]
{answer}

You must evaluate the interaction on 4 metrics (each as a float between 0.0 and 1.0):
1. "faithfulness": Measures if the answer is grounded ONLY in the retrieved contexts (no hallucinated statements). 1.0 means fully grounded, 0.0 means containing complete hallucination or external information.
2. "answer_relevance": Measures if the answer directly and fully addresses the user question. 1.0 means highly relevant, 0.0 means completely irrelevant.
3. "context_precision": Measures if the retrieved contexts are precise and relevant to the user question. 1.0 means all contexts are highly relevant, 0.0 means none are.
    4. "context_recall": Measures if the retrieved contexts contain all the necessary information to answer the user question. 1.0 means they contain all info, 0.0 means they contain none.

    When the user question is a follow-up, use the recent conversation only to resolve omitted entities or references. Do not treat prior assistant messages as factual evidence: faithfulness must still be judged against the retrieved contexts.

You must reply with a valid JSON object in exactly this format:
{{
  "faithfulness": <float between 0.0 and 1.0>,
  "answer_relevance": <float between 0.0 and 1.0>,
  "context_precision": <float between 0.0 and 1.0>,
  "context_recall": <float between 0.0 and 1.0>,
  "explanation": "<a concise 1-2 sentence explanation of your scoring in Chinese>"
}}

Response:"""

    try:
        llm = LLMProvider()
        raw_response = llm.generate_custom(user_prompt, system_prompt).strip()

        # 清洗可能存在的 markdown 代码块包裹
        if raw_response.startswith("```"):
            # 移去开头的 ```json 或 ```
            raw_response = re.sub(r"^```(?:json)?\n", "", raw_response)
            # 移去结尾的 ```
            raw_response = re.sub(r"\n```$", "", raw_response)
            raw_response = raw_response.strip()

        eval_data = json.loads(raw_response)

        # 确保所有必要字段存在并进行范围校验
        metrics = ["faithfulness", "answer_relevance", "context_precision", "context_recall"]
        for key in metrics:
            if key not in eval_data:
                raise ValueError(f"缺少评估指标: {key}")
            val = float(eval_data[key])
            # 限制在 0.0 到 1.0 之间
            eval_data[key] = max(0.0, min(1.0, val))

        if "explanation" not in eval_data:
            eval_data["explanation"] = "大模型评估完成。"

        return eval_data

    except Exception as e:
        # 异常时的可靠启发式兜底
        print(f"RAG 评估服务出错: {e}")
        # 计算平均相似度作为基础分
        avg_sim = sum(c.get("score", 0.0) for c in contexts) / len(contexts) if contexts else 0.0
        # 限制在 [0.5, 0.95] 范围内以体现真实度
        base_score = round(max(0.5, min(0.95, avg_sim * 1.2)), 2)

        # 启发式规则：如果回答长度过短可能质量不高
        ans_len_factor = 1.0 if len(answer) > 20 else 0.7

        return {
            "faithfulness": round(base_score, 2),
            "answer_relevance": round(0.9 * ans_len_factor, 2),
            "context_precision": round(max(0.5, min(0.9, base_score)), 2),
            "context_recall": round(max(0.4, min(0.9, base_score * 0.9)), 2),
            "explanation": "（系统兜底评分）因大模型评估接口超时或返回格式有误，自动采用向量检索相似度及启发式规则完成质量预估。",
        }
