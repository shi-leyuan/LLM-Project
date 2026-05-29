import { useEffect, useMemo, useState } from "react";
import {
  Eye,
  FileText,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
} from "lucide-react";

import {
  chunkFile,
  deleteFile,
  getFileChunks,
  indexFile,
  listFiles,
  normalizeError,
  parseFile,
  rebuildFile,
  uploadFile,
} from "../api";

import EmptyState from "../components/EmptyState";
import Modal from "../components/Modal";
import StatusBadge from "../components/StatusBadge";

function formatBytes(bytes = 0) {
  if (!bytes) return "0 B";

  const units = ["B", "KB", "MB", "GB"];
  let size = bytes;
  let index = 0;

  while (size >= 1024 && index < units.length - 1) {
    size /= 1024;
    index += 1;
  }

  return `${size.toFixed(index ? 1 : 0)} ${units[index]}`;
}

export default function FileManagerPage({ onChanged }) {
  const [files, setFiles] = useState([]);
  const [filter, setFilter] = useState("");
  const [message, setMessage] = useState("");
  const [uploading, setUploading] = useState(false);
  const [busy, setBusy] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [chunks, setChunks] = useState([]);

  const filteredFiles = useMemo(() => {
    const keyword = filter.trim().toLowerCase();

    if (!keyword) return files;

    return files.filter((file) => {
      const fileName = file.file_name?.toLowerCase() || "";
      const status = file.status?.toLowerCase() || "";

      return fileName.includes(keyword) || status.includes(keyword);
    });
  }, [files, filter]);

  async function refresh() {
    try {
      const data = await listFiles();
      setFiles(data);
      onChanged?.();
    } catch (error) {
      setMessage(normalizeError(error, "获取文件失败"));
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = "";

    if (!file) return;

    setUploading(true);

    try {
      const result = await uploadFile(file);
      setMessage(result.message || "上传完成");
      await refresh();
    } catch (error) {
      setMessage(normalizeError(error, "上传失败"));
    } finally {
      setUploading(false);
    }
  }

  async function handleAction(file, action, label) {
    setBusy(`${file.file_id}:${label}`);

    try {
      const result = await action(file.file_id);
      setMessage(result.message || `${label}完成`);
      await refresh();
    } catch (error) {
      setMessage(normalizeError(error, `${label}失败`));
    } finally {
      setBusy("");
    }
  }

  async function handleDelete(file) {
    const confirmed = window.confirm(
      `确认删除「${file.file_name}」以及它的解析、分块和向量吗？`
    );

    if (!confirmed) return;

    await handleAction(file, deleteFile, "删除");
  }

  async function openChunks(file) {
    setSelectedFile(file);
    setModalOpen(true);
    setChunks([]);
    setBusy(`${file.file_id}:chunks`);

    try {
      const result = await getFileChunks(file.file_id);
      setChunks(result.chunks || []);
    } catch (error) {
      setMessage(normalizeError(error, "读取 chunk 失败"));
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <h1 className="text-3xl font-bold">知识文件管理</h1>
          <p className="mt-2 text-slate-500">
            上传 PDF、Word、CSV、Excel、TXT 等文件，并对文件执行解析、分块、入库、重建、查看 chunk 和删除。
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <label className="btn-primary flex cursor-pointer items-center gap-2">
            {uploading ? (
              <Loader2 className="animate-spin" size={18} />
            ) : (
              <Upload size={18} />
            )}

            {uploading ? "上传处理中……" : "上传文件"}

            <input
              type="file"
              accept=".pdf,.docx,.csv,.xlsx,.xls,.txt,.md,application/pdf,text/plain,text/csv,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              className="hidden"
              onChange={handleUpload}
              disabled={uploading}
            />
          </label>

          <button
            className="btn-secondary flex items-center gap-2"
            onClick={refresh}
          >
            <RefreshCw size={18} />
            刷新
          </button>
        </div>
      </div>

      {message ? (
        <div className="rounded-2xl border border-blue-100 bg-blue-50 p-4 text-sm text-blue-800">
          {message}
        </div>
      ) : null}

      <div className="card p-4">
        <input
          className="input"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
          placeholder="按文件名或状态筛选……"
        />
      </div>

      {filteredFiles.length === 0 ? (
        <EmptyState
          title="暂无知识文件"
          desc="上传 PDF 后，这里会展示文件处理状态和操作按钮。"
        />
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {filteredFiles.map((file) => (
            <div key={file.file_id} className="card p-5">
              <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-3">
                    <FileText className="text-blue-600" size={20} />

                    <h3 className="max-w-[720px] truncate font-bold">
                      {file.file_name}
                    </h3>

                    <StatusBadge status={file.status} />
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-3 text-sm text-slate-500 md:grid-cols-6">
                    <span>大小：{formatBytes(file.size)}</span>
                    <span>页数：{file.pages || 0}</span>
                    <span>Chunks：{file.chunks || 0}</span>
                    <span>Vectors：{file.vector_count || 0}</span>
                    <span>策略：{file.chunk_strategy || "-"}</span>
                    <span>更新：{file.updated_at || file.uploaded_at || "-"}</span>
                  </div>

                  {file.error ? (
                    <div className="mt-3 rounded-xl bg-red-50 p-3 text-sm text-red-700">
                      {file.error}
                    </div>
                  ) : null}
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    className="btn-secondary"
                    disabled={!!busy}
                    onClick={() => handleAction(file, parseFile, "解析")}
                  >
                    解析
                  </button>

                  <button
                    className="btn-secondary"
                    disabled={!!busy}
                    onClick={() => handleAction(file, chunkFile, "分块")}
                  >
                    分块
                  </button>

                  <button
                    className="btn-secondary"
                    disabled={!!busy}
                    onClick={() => handleAction(file, indexFile, "入库")}
                  >
                    入库
                  </button>

                  <button
                    className="btn-primary"
                    disabled={!!busy}
                    onClick={() => handleAction(file, rebuildFile, "重建")}
                  >
                    重建
                  </button>

                  <button
                    className="btn-secondary flex items-center gap-1"
                    disabled={!!busy}
                    onClick={() => openChunks(file)}
                  >
                    <Eye size={16} />
                    Chunks
                  </button>

                  <button
                    className="btn-danger flex items-center gap-1"
                    disabled={!!busy}
                    onClick={() => handleDelete(file)}
                  >
                    <Trash2 size={16} />
                    删除
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={`Chunk 查看：${selectedFile?.file_name || ""}`}
      >
        {chunks.length ? (
          <div className="space-y-4">
            <div className="text-sm text-slate-500">
              共 {chunks.length} 个 chunk。
            </div>

            {chunks.map((chunk, index) => (
              <div
                key={chunk.chunk_id || index}
                className="rounded-2xl border bg-slate-50 p-4"
              >
                <div className="mb-3 flex flex-wrap gap-3 text-xs text-slate-500">
                  <span className="font-semibold text-blue-700">
                    #{chunk.chunk_index ?? index}
                  </span>

                  <span>页码：{chunk.page || "-"}</span>
                  <span>
                    策略：{chunk.strategy || selectedFile?.chunk_strategy || "-"}
                  </span>
                  <span>长度：{chunk.text?.length || 0}</span>

                  <span className="break-all">ID：{chunk.chunk_id}</span>
                </div>

                <pre className="whitespace-pre-wrap text-sm leading-7 text-slate-700">
                  {chunk.text}
                </pre>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="暂无 Chunk" desc="请先对该文件执行分块或重建。" />
        )}
      </Modal>
    </div>
  );
}