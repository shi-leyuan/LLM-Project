import { useState } from "react";
import { Search } from "lucide-react";

import { normalizeError, searchKnowledge } from "../api";
import EmptyState from "../components/EmptyState";

export default function SearchPage() {
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState(5);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState("");

  async function run() {
    if (!question.trim()) {
      setMsg("请输入检索问题。");
      return;
    }

    setLoading(true);
    setMsg("");

    try {
      const response = await searchKnowledge(question, Number(topK));
      const list = response.results || [];

      setResults(list);

      if (list.length === 0) {
        setMsg("未检索到结果。请确认已上传 PDF 并完成入库，或降低 score_threshold。");
      }
    } catch (error) {
      setResults([]);
      setMsg(normalizeError(error, "检索失败"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">检索测试</h1>
        <p className="mt-2 text-slate-500">
          仅测试向量召回，不调用大模型。
        </p>
      </div>

      <div className="card p-5">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_120px_auto]">
          <textarea
            className="input min-h-[110px]"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="输入检索问题……"
          />

          <label>
            <div className="mb-1 text-sm font-semibold">Top K</div>
            <input
              className="input"
              type="number"
              min="1"
              max="50"
              value={topK}
              onChange={(event) => setTopK(event.target.value)}
            />
          </label>

          <div className="flex items-end">
            <button
              className="btn-primary flex w-full items-center justify-center gap-2"
              disabled={loading}
              onClick={run}
            >
              <Search size={18} />
              {loading ? "检索中……" : "检索"}
            </button>
          </div>
        </div>
      </div>

      {msg ? (
        <div className="rounded-2xl border bg-white p-4 text-sm text-slate-600">
          {msg}
        </div>
      ) : null}

      {results.length === 0 ? (
        <EmptyState
          title="暂无检索结果"
          desc="输入问题后，会展示命中的文件、页码、相似度和 chunk 原文。"
        />
      ) : (
        <div className="space-y-4">
          {results.map((item, index) => (
            <div key={item.chunk_id || index} className="card p-5">
              <div className="mb-3 flex flex-wrap items-center gap-3 text-sm">
                <span className="rounded-full bg-blue-50 px-3 py-1 font-semibold text-blue-700">
                  Top {index + 1}
                </span>

                <span className="font-semibold">
                  {item.file_name || "未知文件"}
                </span>

                <span className="text-slate-500">
                  第 {item.page || "-"} 页
                </span>

                <span className="text-slate-500">
                  chunk #{item.chunk_index ?? "-"}
                </span>

                <span className="text-slate-500">
                  score：{Number(item.score || 0).toFixed(4)}
                </span>
              </div>

              <pre className="whitespace-pre-wrap rounded-2xl bg-slate-50 p-4 text-sm leading-7 text-slate-700">
                {item.text || ""}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}