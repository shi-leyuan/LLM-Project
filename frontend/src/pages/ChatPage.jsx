import { useEffect, useMemo, useRef, useState } from "react";
import { Send, Trash2, Bot, User, FileText, Database, Loader2 } from "lucide-react";
import { chat } from "../api";

const CHAT_STORAGE_KEY = "bus_rag_chat_messages_v1";

function loadStoredMessages() {
  try {
    const raw = localStorage.getItem(CHAT_STORAGE_KEY);
    if (!raw) return [];
    const data = JSON.parse(raw);
    return Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}

function saveStoredMessages(messages) {
  try {
    localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(messages));
  } catch (error) {
    console.warn("保存会话记录失败：", error);
  }
}

function formatTime(value) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return "";
  }
}

function SourceList({ sources }) {
  if (!sources || sources.length === 0) {
    return null;
  }

  return (
    <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
      <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-700">
        <FileText size={16} />
        检索来源
      </div>

      <div className="space-y-2">
        {sources.map((source, index) => (
          <details
            key={source.chunk_id || `${source.file_id}-${index}`}
            className="rounded-lg border border-slate-200 bg-white p-3"
          >
            <summary className="cursor-pointer text-sm text-slate-700">
              <span className="font-medium">
                {source.file_name || "未知文件"}
              </span>
              {source.page ? (
                <span className="ml-2 text-slate-500">第 {source.page} 页</span>
              ) : null}
              {typeof source.score === "number" ? (
                <span className="ml-2 text-slate-500">
                  相似度：{source.score.toFixed(4)}
                </span>
              ) : null}
            </summary>

            <div className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-600">
              {source.text || source.content || source.preview || "暂无内容"}
            </div>
          </details>
        ))}
      </div>
    </div>
  );
}

export default function Chat() {
  const [messages, setMessages] = useState(() => loadStoredMessages());
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  const hasMessages = messages.length > 0;

  const messageCountText = useMemo(() => {
    return hasMessages ? `当前会话共 ${messages.length} 条消息` : "当前暂无会话记录";
  }, [hasMessages, messages.length]);

  useEffect(() => {
    saveStoredMessages(messages);
  }, [messages]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend() {
    const content = question.trim();
    if (!content || loading) return;

    const userMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setQuestion("");
    setLoading(true);

    try {
      const result = await chat({
        question: content,
      });

      const assistantMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: result.answer || "未获取到回答。",
        mode: result.mode || "",
        message: result.message || "",
        sources: result.sources || [],
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (error) {
      const assistantMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content:
          error?.response?.data?.detail ||
          error?.message ||
          "请求失败，请检查后端服务或模型 API 配置。",
        mode: "error",
        message: "请求失败",
        sources: [],
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } finally {
      setLoading(false);
    }
  }

  function handleClear() {
    const confirmed = window.confirm("确定要清空当前会话记录吗？此操作只会清空前端显示记录，不会删除知识库和向量库。");
    if (!confirmed) return;

    setMessages([]);
    localStorage.removeItem(CHAT_STORAGE_KEY);
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="flex h-[calc(100vh-120px)] flex-col gap-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h1 className="text-xl font-bold text-slate-900">RAG 问答</h1>
            <p className="mt-1 text-sm text-slate-500">
              会话记录会自动保存在当前浏览器中，切换页面或刷新后不会丢失。
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-slate-100 px-3 py-2 text-sm text-slate-600">
              {messageCountText}
            </div>

            <button
              onClick={handleClear}
              disabled={!hasMessages || loading}
              className="inline-flex items-center gap-2 rounded-xl border border-red-200 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Trash2 size={16} />
              清空会话
            </button>
          </div>
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        {!hasMessages ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="mb-4 rounded-full bg-blue-50 p-5 text-blue-600">
              <Bot size={36} />
            </div>
            <h2 className="text-lg font-semibold text-slate-900">
              开始一次 RAG 对话
            </h2>
            <p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">
              如果已经上传并构建知识库，系统会优先结合检索到的文档内容回答。
              如果没有上传文件，也可以直接使用已配置的大模型 API 自身知识进行普通对话。
            </p>
          </div>
        ) : (
          <div className="space-y-5">
            {messages.map((item) => {
              const isUser = item.role === "user";

              return (
                <div
                  key={item.id}
                  className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {!isUser ? (
                    <div className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-50 text-blue-600">
                      <Bot size={18} />
                    </div>
                  ) : null}

                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 ${
                      isUser
                        ? "bg-blue-600 text-white"
                        : "border border-slate-200 bg-slate-50 text-slate-800"
                    }`}
                  >
                    <div className="whitespace-pre-wrap text-sm leading-7">
                      {item.content}
                    </div>

                    {!isUser ? (
                      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                        {item.mode ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-white px-2 py-1">
                            <Database size={12} />
                            {item.mode === "rag"
                              ? "RAG 增强"
                              : item.mode === "llm_only"
                              ? "大模型直接回答"
                              : item.mode === "llm_only_no_hit"
                              ? "未命中知识库，模型回答"
                              : item.mode === "error"
                              ? "请求失败"
                              : item.mode}
                          </span>
                        ) : null}

                        {item.message ? (
                          <span className="rounded-full bg-white px-2 py-1">
                            {item.message}
                          </span>
                        ) : null}

                        <span className="rounded-full bg-white px-2 py-1">
                          {formatTime(item.created_at)}
                        </span>
                      </div>
                    ) : (
                      <div className="mt-2 text-right text-xs text-blue-100">
                        {formatTime(item.created_at)}
                      </div>
                    )}

                    {!isUser ? <SourceList sources={item.sources} /> : null}
                  </div>

                  {isUser ? (
                    <div className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-600">
                      <User size={18} />
                    </div>
                  ) : null}
                </div>
              );
            })}

            {loading ? (
              <div className="flex justify-start gap-3">
                <div className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-50 text-blue-600">
                  <Bot size={18} />
                </div>
                <div className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
                  <Loader2 size={16} className="animate-spin" />
                  思考中...
                </div>
              </div>
            ) : null}

            <div ref={bottomRef} />
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex gap-3">
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="请输入问题，Enter 发送，Shift + Enter 换行"
            className="min-h-[52px] flex-1 resize-none rounded-xl border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
          />

          <button
            onClick={handleSend}
            disabled={!question.trim() || loading}
            className="inline-flex min-w-[110px] items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            {loading ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
            发送
          </button>
        </div>
      </div>
    </div>
  );
}