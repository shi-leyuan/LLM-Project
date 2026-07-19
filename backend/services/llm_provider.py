from typing import List, Dict, Optional
import requests
from openai import OpenAI
from core.config import settings


class LLMProvider:
    def generate(
        self,
        question: str,
        contexts: List[Dict],
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """
        contexts 有内容：RAG 模式，优先根据上传资料回答。
        contexts 为空：普通聊天模式，使用大模型自身知识回答。
        """
        if contexts:
            prompt = self._build_rag_prompt(question, contexts)
            system_prompt = "你是一个严谨的公交行业 RAG 知识库问答助手。"
        else:
            prompt = self._build_plain_prompt(question)
            system_prompt = "你是一个专业、严谨、友好的中文智能助手。"

        mode = settings.LLM_MODE.lower()

        if mode == "api":
            return self._generate_by_api(prompt, system_prompt, history)

        if mode == "ollama":
            return self._generate_by_ollama(prompt, system_prompt, history)

        raise RuntimeError(f"不支持的 LLM_MODE: {settings.LLM_MODE}")

    def generate_custom(self, prompt: str, system_prompt: str) -> str:
        mode = settings.LLM_MODE.lower()
        if mode == "api":
            return self._generate_by_api(prompt, system_prompt)
        if mode == "ollama":
            return self._generate_by_ollama(prompt, system_prompt)
        raise RuntimeError(f"不支持的 LLM_MODE: {settings.LLM_MODE}")

    def model_name(self) -> str:
        return (
            settings.LLM_MODEL
            if settings.LLM_MODE.lower() == "api"
            else settings.LOCAL_LLM_MODEL
        )

    def _build_plain_prompt(self, question: str) -> str:
        """
        没有上传文件 / 没有检索资料时，允许模型使用自身知识回答。
        """
        return f"""你是一个专业、严谨、友好的中文智能助手。

当前没有可用的上传资料，或者没有检索到相关资料。
请直接基于你自身的通用知识回答用户问题。

回答要求：
1. 使用中文回答。
2. 结构清晰，必要时分点说明。
3. 如果问题涉及实时信息、政策法规、价格、时间等可能变化的内容，请说明可能需要以最新官方信息为准。
4. 不要声称你查阅了上传文件或本地知识库。

【用户问题】
{question}

请开始回答："""

    def _build_rag_prompt(self, question: str, contexts: List[Dict]) -> str:
        """
        有上传资料并检索到片段时，使用 RAG 增强。
        """
        context_text = "\n\n".join(
            f"[来源{idx}] 文件：{c.get('file_name', '未知文件')}；"
            f"页码：{c.get('page', '未知')}；片段：\n{c.get('text', '')}"
            for idx, c in enumerate(contexts, start=1)
        )

        return f"""你是一个严谨的公交行业知识库问答助手。

请根据【已检索到的上传资料】优先回答问题。

回答规则：
1. 如果资料中有明确依据，请优先依据资料回答。
2. 如果资料只能部分回答，请先说明“根据已上传资料”，再补充必要的通用知识。
3. 如果资料与问题无关，基于你的通用知识进行回答。
4. 不要编造上传资料中不存在的具体条款、页码、数字。
5. 回答要使用中文，结构清晰。
6. 如果使用了上传资料，回答末尾给出引用来源，格式为：来源：文件名，第X页。

【已检索到的上传资料】
{context_text}

【用户问题】
{question}

请开始回答："""

    def _sanitize_history(
        self,
        history: Optional[List[Dict[str, str]]],
    ) -> List[Dict[str, str]]:
        return [
            {"role": item["role"], "content": item["content"]}
            for item in (history or [])
            if item.get("role") in {"user", "assistant"} and item.get("content")
        ]

    def _generate_by_api(
        self,
        prompt: str,
        system_prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        if not settings.LLM_API_KEY:
            raise RuntimeError(
                "LLM_API_KEY 为空，请在 backend/.env 中配置 API Key，或切换 LLM_MODE=ollama。"
            )

        client = OpenAI(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_API_BASE,
        )

        resp = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[{"role": "system", "content": system_prompt}]
            + self._sanitize_history(history)
            + [{"role": "user", "content": prompt}],
            temperature=0.3,
        )

        return resp.choices[0].message.content or ""

    def _generate_by_ollama(
        self,
        prompt: str,
        system_prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        url = settings.LOCAL_LLM_BASE.rstrip("/") + "/api/chat"

        payload = {
            "model": settings.LOCAL_LLM_MODEL,
            "messages": [{"role": "system", "content": system_prompt}]
            + self._sanitize_history(history)
            + [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {
                "temperature": 0.3,
            },
        }

        resp = requests.post(url, json=payload, timeout=180)

        if resp.status_code >= 400:
            raise RuntimeError(f"Ollama 调用失败：{resp.text}")

        data = resp.json()
        return data.get("message", {}).get("content", "")
