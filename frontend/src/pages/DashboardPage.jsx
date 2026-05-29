import { Database, FileText, Layers, Server } from "lucide-react";
import StatCard from "../components/StatCard";

export default function DashboardPage({
  health,
  stats,
  vectorStats,
  onNavigate,
}) {
  const byFile = vectorStats?.by_file || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">
            公交大模型 RAG 管理控制台
          </h1>
          <p className="mt-2 text-slate-500">
            集中管理 PDF 文件、分块策略、向量库、检索召回与问答生成。
          </p>
        </div>

        <div className="flex gap-3">
          <button
            className="btn-secondary"
            onClick={() => onNavigate("config")}
          >
            RAG 配置管理
          </button>

          <button
            className="btn-primary"
            onClick={() => onNavigate("files")}
          >
            上传文件
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="知识文件"
          value={stats?.files ?? vectorStats?.total_files ?? 0}
          desc="已上传文件总数"
          icon={FileText}
        />

        <StatCard
          title="Chunk 数量"
          value={stats?.chunks ?? vectorStats?.total_chunks ?? 0}
          desc="已持久化分块数量"
          icon={Layers}
        />

        <StatCard
          title="向量数量"
          value={stats?.vectors ?? vectorStats?.total_vectors ?? 0}
          desc="当前向量库记录数"
          icon={Database}
        />

        <StatCard
          title="模型模式"
          value={health?.llm_mode || stats?.llm_mode || "-"}
          desc={stats?.model || "当前回答模型"}
          icon={Server}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="card p-6 xl:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-bold">文件入库概览</h2>

            <button
              className="text-sm font-medium text-blue-600"
              onClick={() => onNavigate("vectors")}
            >
              查看向量库
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-3 pr-4">文件</th>
                  <th className="py-3 pr-4">状态</th>
                  <th className="py-3 pr-4">Chunks</th>
                  <th className="py-3 pr-4">Vectors</th>
                  <th className="py-3 pr-4">策略</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {byFile.length ? (
                  byFile.slice(0, 8).map((item) => (
                    <tr key={item.file_id}>
                      <td className="max-w-[340px] truncate py-3 pr-4 font-medium">
                        {item.file_name}
                      </td>

                      <td className="py-3 pr-4 text-slate-500">
                        {item.status}
                      </td>

                      <td className="py-3 pr-4">{item.chunks}</td>

                      <td className="py-3 pr-4">{item.vector_count}</td>

                      <td className="py-3 pr-4 text-slate-500">
                        {item.chunk_strategy || "-"}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td
                      colSpan="5"
                      className="py-10 text-center text-slate-500"
                    >
                      暂无入库文件，请先上传 PDF。
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card p-6">
          <h2 className="text-lg font-bold">推荐流程</h2>

          <ol className="mt-4 space-y-4 text-sm text-slate-600">
            <li className="flex gap-3">
              <span className="step-index">1</span>
              <span>在“RAG 配置”里选择分块策略和参数。</span>
            </li>

            <li className="flex gap-3">
              <span className="step-index">2</span>
              <span>在“知识文件”上传 PDF，并执行解析、分块、入库。</span>
            </li>

            <li className="flex gap-3">
              <span className="step-index">3</span>
              <span>在“向量库管理”查看或删除向量。</span>
            </li>

            <li className="flex gap-3">
              <span className="step-index">4</span>
              <span>先检索测试，再 RAG 问答。</span>
            </li>
          </ol>
        </div>
      </div>
    </div>
  );
}