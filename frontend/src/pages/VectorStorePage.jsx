import { useEffect, useMemo, useState } from "react";
import { Database, RefreshCw, RotateCcw, Trash2 } from "lucide-react";

import {
  clearVectorStore,
  deleteChunkVector,
  deleteFileVectors,
  getVectorStats,
  listFiles,
  listVectorItems,
  normalizeError,
  rebuildVectorStore,
} from "../api";

import EmptyState from "../components/EmptyState";
import Modal from "../components/Modal";
import StatCard from "../components/StatCard";

export default function VectorStorePage({ onChanged }) {
  const [stats, setStats] = useState(null);
  const [files, setFiles] = useState([]);
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);

  const [fileId, setFileId] = useState("");
  const [limit, setLimit] = useState(100);
  const [offset, setOffset] = useState(0);

  const [selected, setSelected] = useState(null);
  const [msg, setMsg] = useState("");
  const [loading, setLoading] = useState(false);

  const current = useMemo(() => {
    return files.find((file) => file.file_id === fileId);
  }, [files, fileId]);

  async function refresh(nextOffset = offset) {
    setLoading(true);

    try {
      const [statsData, filesData, vectorData] = await Promise.all([
        getVectorStats(),
        listFiles(),
        listVectorItems({
          fileId,
          limit: Number(limit),
          offset: nextOffset,
        }),
      ]);

      setStats(statsData);
      setFiles(filesData);
      setItems(vectorData.items || []);
      setTotal(vectorData.total || 0);
      setOffset(nextOffset);

      onChanged?.();
    } catch (error) {
      setMsg(normalizeError(error, "读取向量库失败"));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh(0);
  }, [fileId, limit]);

  async function removeChunk(item) {
    const confirmed = window.confirm(`确认删除 chunk 向量：${item.chunk_id}？`);
    if (!confirmed) return;

    setLoading(true);

    try {
      const result = await deleteChunkVector(item.chunk_id);
      setMsg(result.message || "已删除");

      await refresh(offset);
    } catch (error) {
      setMsg(normalizeError(error, "删除失败"));
    } finally {
      setLoading(false);
    }
  }

  async function removeFileVec(id = fileId) {
    if (!id) {
      setMsg("请先选择一个文件。");
      return;
    }

    const file = files.find((item) => item.file_id === id);
    const confirmed = window.confirm(
      `确认删除「${file?.file_name || id}」的全部向量吗？`
    );

    if (!confirmed) return;

    setLoading(true);

    try {
      const result = await deleteFileVectors(id);
      setMsg(result.message || "已删除文件向量");

      await refresh(0);
    } catch (error) {
      setMsg(normalizeError(error, "删除文件向量失败"));
    } finally {
      setLoading(false);
    }
  }

  async function clearAll() {
    const confirmed = window.confirm("确认清空整个向量库吗？");
    if (!confirmed) return;

    setLoading(true);

    try {
      const result = await clearVectorStore();
      setMsg(result.message || "向量库已清空");

      await refresh(0);
    } catch (error) {
      setMsg(normalizeError(error, "清空失败"));
    } finally {
      setLoading(false);
    }
  }

  async function rebuildAll() {
    const confirmed = window.confirm("确认根据当前 RAG 配置重建全部向量库吗？");
    if (!confirmed) return;

    setLoading(true);

    try {
      const result = await rebuildVectorStore();

      const rebuiltCount = result.rebuilt?.length || 0;
      const failedCount = result.failed?.length || 0;

      setMsg(
        `${result.message || "重建完成"} 成功：${rebuiltCount}，失败：${failedCount}`
      );

      await refresh(0);
    } catch (error) {
      setMsg(normalizeError(error, "重建失败"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <h1 className="text-3xl font-bold">向量库管理</h1>
          <p className="mt-2 text-slate-500">
            查看向量库统计、筛选、删除、清空或重建。
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            className="btn-secondary flex items-center gap-2"
            onClick={() => refresh(offset)}
            disabled={loading}
          >
            <RefreshCw size={18} />
            刷新
          </button>

          <button
            className="btn-secondary flex items-center gap-2"
            onClick={rebuildAll}
            disabled={loading}
          >
            <RotateCcw size={18} />
            重建全部
          </button>

          <button
            className="btn-danger flex items-center gap-2"
            onClick={clearAll}
            disabled={loading}
          >
            <Trash2 size={18} />
            清空
          </button>
        </div>
      </div>

      {msg ? (
        <div className="rounded-2xl border border-blue-100 bg-blue-50 p-4 text-sm text-blue-800">
          {msg}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="向量库类型"
          value={stats?.vector_store || "-"}
          desc={stats?.embedding_model || "Embedding"}
          icon={Database}
        />

        <StatCard title="总向量数" value={stats?.total_vectors || 0} />

        <StatCard
          title="总文件数"
          value={stats?.total_files || 0}
          desc={`已入库：${stats?.indexed_files || 0}`}
        />

        <StatCard title="总 Chunk 数" value={stats?.total_chunks || 0} />
      </div>

      <div className="card p-5">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
          <label className="lg:col-span-2">
            <div className="mb-1 text-sm font-semibold">按文件筛选</div>

            <select
              className="input"
              value={fileId}
              onChange={(event) => {
                setFileId(event.target.value);
                setOffset(0);
              }}
            >
              <option value="">全部文件</option>

              {files.map((file) => (
                <option key={file.file_id} value={file.file_id}>
                  {file.file_name}
                </option>
              ))}
            </select>
          </label>

          <label>
            <div className="mb-1 text-sm font-semibold">每页数量</div>

            <select
              className="input"
              value={limit}
              onChange={(event) => setLimit(Number(event.target.value))}
            >
              {[20, 50, 100, 200, 500].map((number) => (
                <option key={number} value={number}>
                  {number}
                </option>
              ))}
            </select>
          </label>

          <div className="flex items-end">
            <button
              className="btn-danger w-full"
              onClick={() => removeFileVec(fileId)}
              disabled={!fileId || loading}
            >
              删除当前文件向量
            </button>
          </div>
        </div>

        {current ? (
          <div className="mt-3 text-sm text-slate-500">
            当前文件：{current.file_name} · vectors {current.vector_count || 0}
          </div>
        ) : null}
      </div>

      {items.length === 0 ? (
        <EmptyState
          title="暂无向量记录"
          desc="请先完成文件入库，或调整筛选条件。"
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3">文件</th>
                  <th className="px-5 py-3">页</th>
                  <th className="px-5 py-3">Chunk</th>
                  <th className="px-5 py-3">维度</th>
                  <th className="px-5 py-3">文本预览</th>
                  <th className="px-5 py-3">操作</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.chunk_id} className="align-top">
                    <td className="max-w-[260px] px-5 py-4 font-medium">
                      <div className="truncate">{item.file_name}</div>
                    </td>

                    <td className="px-5 py-4 text-slate-500">
                      {item.page || "-"}
                    </td>

                    <td className="px-5 py-4 text-slate-500">
                      #{item.chunk_index ?? "-"}
                    </td>

                    <td className="px-5 py-4 text-slate-500">
                      {item.vector_dim || "-"}
                    </td>

                    <td className="max-w-[520px] px-5 py-4 text-slate-600">
                      <div className="line-clamp-2">
                        {item.text_preview || item.text}
                      </div>
                    </td>

                    <td className="px-5 py-4">
                      <div className="flex gap-2">
                        <button
                          className="btn-secondary px-3 py-1.5 text-xs"
                          onClick={() => setSelected(item)}
                        >
                          查看
                        </button>

                        <button
                          className="btn-danger px-3 py-1.5 text-xs"
                          onClick={() => removeChunk(item)}
                          disabled={loading}
                        >
                          删除
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t px-5 py-4 text-sm text-slate-500">
            <span>
              共 {total} 条，当前 {total ? offset + 1 : 0} -{" "}
              {Math.min(offset + Number(limit), total)}
            </span>

            <div className="flex gap-2">
              <button
                className="btn-secondary"
                disabled={offset <= 0 || loading}
                onClick={() => refresh(Math.max(0, offset - Number(limit)))}
              >
                上一页
              </button>

              <button
                className="btn-secondary"
                disabled={offset + Number(limit) >= total || loading}
                onClick={() => refresh(offset + Number(limit))}
              >
                下一页
              </button>
            </div>
          </div>
        </div>
      )}

      <Modal
        open={!!selected}
        title="向量条目详情"
        onClose={() => setSelected(null)}
      >
        {selected ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-3 text-sm md:grid-cols-2">
              <div>
                <b>chunk_id：</b>
                <span className="break-all text-slate-600">
                  {selected.chunk_id}
                </span>
              </div>

              <div>
                <b>file_id：</b>
                <span className="break-all text-slate-600">
                  {selected.file_id}
                </span>
              </div>

              <div>
                <b>文件：</b>
                {selected.file_name}
              </div>

              <div>
                <b>页码：</b>
                {selected.page || "-"}
              </div>

              <div>
                <b>chunk_index：</b>
                {selected.chunk_index ?? "-"}
              </div>

              <div>
                <b>vector_dim：</b>
                {selected.vector_dim || "-"}
              </div>
            </div>

            <pre className="max-h-[460px] overflow-auto whitespace-pre-wrap rounded-2xl bg-slate-50 p-4 text-sm leading-7 text-slate-700">
              {selected.text || selected.text_preview}
            </pre>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}