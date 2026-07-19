import { useEffect, useMemo, useRef, useState } from "react";
import { Send, Trash2, Bot, User, FileText, Database, Loader2, Gauge, Award } from "lucide-react";
import { chat, deleteConversation } from "../api";

const CHAT_STORAGE_KEY = "bus_rag_chat_state_v2";

function createConversationId() {
  return crypto.randomUUID();
}

function loadStoredChat() {
  try {
    const raw = localStorage.getItem(CHAT_STORAGE_KEY);
    if (!raw) {
      return { conversationId: createConversationId(), messages: [] };
    }
    const data = JSON.parse(raw);
    if (!data || !Array.isArray(data.messages) || !data.conversationId) {
      return { conversationId: createConversationId(), messages: [] };
    }
    return data;
  } catch {
    return { conversationId: createConversationId(), messages: [] };
  }
}

function saveStoredChat(conversationId, messages) {
  try {
    localStorage.setItem(
      CHAT_STORAGE_KEY,
      JSON.stringify({ conversationId, messages })
    );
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

function CircularProgress({ value, label, color, size = 64, strokeWidth = 6 }) {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (value * circumference);

  return (
    <div className="flex flex-col items-center gap-1.5 p-3 rounded-xl bg-slate-50 border border-slate-100 shadow-sm">
      <div className="relative" style={{ width: size, height: size }}>
        <svg className="w-full h-full transform -rotate-90">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            className="stroke-slate-200 fill-none"
            strokeWidth={strokeWidth}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            className={`${color} fill-none transition-all duration-1000 ease-out`}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center text-xs font-bold text-slate-700">
          {Math.round(value * 100)}%
        </div>
      </div>
      <span className="text-[11px] text-slate-600 font-semibold text-center">{label}</span>
    </div>
  );
}

function OverallDonut({ value, size = 120, strokeWidth = 10 }) {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (value * circumference);

  let strokeColor = "stroke-blue-600";
  let bgColor = "bg-blue-50/50";
  let textColor = "text-blue-600";
  
  if (value >= 0.85) {
    strokeColor = "stroke-emerald-500";
    bgColor = "bg-emerald-50/50";
    textColor = "text-emerald-600";
  } else if (value >= 0.7) {
    strokeColor = "stroke-blue-500";
    bgColor = "bg-blue-50/50";
    textColor = "text-blue-600";
  } else if (value >= 0.5) {
    strokeColor = "stroke-amber-500";
    bgColor = "bg-amber-50/50";
    textColor = "text-amber-600";
  } else {
    strokeColor = "stroke-rose-500";
    bgColor = "bg-rose-50/50";
    textColor = "text-rose-600";
  }

  return (
    <div className="flex flex-col items-center gap-3">
      <div className="relative" style={{ width: size, height: size }}>
        <svg className="w-full h-full transform -rotate-90">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            className="stroke-slate-100 fill-none"
            strokeWidth={strokeWidth}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            className={`${strokeColor} fill-none transition-all duration-1000 ease-out`}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-3xl font-black text-slate-800 leading-none">{Math.round(value * 100)}</span>
          <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider mt-1">分</span>
        </div>
      </div>
      <div className={`px-3 py-1 rounded-full text-xs font-bold ${bgColor} ${textColor}`}>
        {value >= 0.85 ? "优秀" : value >= 0.7 ? "良好" : value >= 0.5 ? "一般" : "差"}
      </div>
    </div>
  );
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
  const [initialChat] = useState(() => loadStoredChat());
  const [messages, setMessages] = useState(initialChat.messages);
  const [conversationId, setConversationId] = useState(initialChat.conversationId);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  const hasMessages = messages.length > 0;

  const messageCountText = useMemo(() => {
    return hasMessages ? `当前会话共 ${messages.length} 条消息` : "当前暂无会话记录";
  }, [hasMessages, messages.length]);

  const latestAssistantMessage = useMemo(() => {
    return [...messages].reverse().find((m) => m.role === "assistant") || null;
  }, [messages]);

  const lastEvaluation = latestAssistantMessage?.evaluation || null;
  const isStructuredTransitReply = latestAssistantMessage?.mode?.startsWith("transit_sql");

  useEffect(() => {
    saveStoredChat(conversationId, messages);
  }, [conversationId, messages]);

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
        conversation_id: conversationId,
      });

      if (result.conversation_id && result.conversation_id !== conversationId) {
        setConversationId(result.conversation_id);
      }

      const assistantMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: result.answer || "未获取到回答。",
        mode: result.answer_mode || result.mode || "",
        message: result.message || "",
        sources: result.sources || [],
        evaluation: result.evaluation || null,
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
        evaluation: null,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } finally {
      setLoading(false);
    }
  }

  async function handleClear() {
    const confirmed = window.confirm("确定要清空当前会话记忆吗？这不会删除知识库和向量库。");
    if (!confirmed) return;

    const previousConversationId = conversationId;
    setMessages([]);
    setConversationId(createConversationId());

    try {
      await deleteConversation(previousConversationId);
    } catch (error) {
      console.warn("清理服务端会话记忆失败：", error);
    }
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
              当前会话会保存在服务端；模型会参考最近 20 轮对话理解追问，刷新页面后仍可继续。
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

      <div className="flex flex-1 flex-col gap-4 md:flex-row min-h-0">
        {/* Left Column: Chat Area */}
        <div className="flex flex-1 flex-col gap-4 min-h-0">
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
                              <span className="inline-flex items-center gap-1 rounded-full bg-white px-2 py-1 font-semibold">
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
                              <span className="rounded-full bg-white px-2 py-1 font-semibold">
                                {item.message}
                              </span>
                            ) : null}

                            {item.evaluation ? (
                              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-100 px-2 py-1 font-bold">
                                <Gauge size={12} />
                                RAG 得分：{Math.round(((item.evaluation.faithfulness + item.evaluation.answer_relevance + item.evaluation.context_precision + item.evaluation.context_recall) / 4) * 100)}分
                              </span>
                            ) : null}

                            <span className="rounded-full bg-white px-2 py-1 font-semibold">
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

        {/* Right Column: RAG Evaluation Panel */}
        <div className="w-full md:w-80 shrink-0 flex flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-sm overflow-y-auto">
          <div className="mb-4 flex items-center gap-2 pb-3 border-b border-slate-100">
            <Gauge className="text-blue-600 animate-pulse" size={20} />
            <h3 className="text-base font-bold text-slate-800">
              {isStructuredTransitReply ? "本轮结构化查询评分" : "本轮 RAG 质量评估"}
            </h3>
          </div>

          {lastEvaluation ? (
            <div className="flex-1 flex flex-col gap-6">
              {/* Overall Score Circle */}
              <div className="flex justify-center py-4 bg-slate-50/50 rounded-2xl border border-slate-100/50">
                <OverallDonut
                  value={
                    (lastEvaluation.faithfulness +
                      lastEvaluation.answer_relevance +
                      lastEvaluation.context_precision +
                      lastEvaluation.context_recall) /
                    4
                  }
                />
              </div>

              {/* 4 Dimension metrics circular progress */}
              <div className="grid grid-cols-2 gap-3">
                <CircularProgress
                  value={lastEvaluation.faithfulness}
                  label="忠实度"
                  color="stroke-emerald-500"
                />
                <CircularProgress
                  value={lastEvaluation.answer_relevance}
                  label="回答相关性"
                  color="stroke-blue-500"
                />
                <CircularProgress
                  value={lastEvaluation.context_precision}
                  label="上下文精准"
                  color="stroke-amber-500"
                />
                <CircularProgress
                  value={lastEvaluation.context_recall}
                  label="上下文召回"
                  color="stroke-violet-500"
                />
              </div>

              {/* Audit Explanation */}
              <div className="mt-2 p-4 rounded-2xl border border-blue-100/40 bg-blue-50/20 text-slate-700">
                <div className="flex items-center gap-1.5 mb-2 text-xs font-bold text-blue-700">
                  <Award size={14} />
                  审计评语
                </div>
                <p className="text-xs leading-relaxed text-slate-600 italic">
                  "{lastEvaluation.explanation}"
                </p>
              </div>

              <div className="text-[10px] text-slate-400 leading-normal mt-auto pt-4 border-t border-slate-100">
                {isStructuredTransitReply
                  ? "注：本轮由结构化数据库直接查询，按系统规则固定评分为 100 分。"
                  : "注：评分参考 Ragas 评测指标，由本地大模型充当裁判（LLM-as-a-judge）通过单次推理进行自动审计打分。"}
              </div>
            </div>
          ) : isStructuredTransitReply ? (
            <div className="flex-1 flex flex-col items-center justify-center py-12 text-center">
              <Award className="text-emerald-500 stroke-[1.5] mb-3" size={42} />
              <p className="text-sm font-bold text-slate-700">结构化查询，无需 RAG 评分</p>
              <p className="mt-1 max-w-[220px] text-xs leading-normal text-slate-400">
                本轮答案直接由公交线路与乘车记录数据库生成，未使用向量检索或大模型生成，因此不展示 RAG 质量分数。
              </p>
            </div>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center py-12 text-center">
              <Award className="text-slate-300 stroke-[1.5] mb-3" size={42} />
              <p className="text-sm font-bold text-slate-700">暂无评估数据</p>
              <p className="mt-1 max-w-[200px] text-xs leading-normal text-slate-400">
                在左侧发起一次 RAG 对话（使用本地知识库资料），系统将在此实时渲染本轮检索与答复的质量审计图表。
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
