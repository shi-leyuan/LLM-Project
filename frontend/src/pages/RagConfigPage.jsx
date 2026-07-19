import { useEffect, useState } from "react";
import { getRagConfig, normalizeError, saveRagConfig } from "../api";

const chunkStrategyOptions = [
  ["recursive", "recursive：递归分块，推荐"],
  ["fixed", "fixed：固定长度分块"],
  ["paragraph", "paragraph：按段落分块"],
  ["page", "page：按页分块"],
];

function Field({ label, desc, children }) {
  return (
    <label className="block">
      <div className="mb-1 font-semibold text-slate-800">{label}</div>

      {desc ? (
        <div className="mb-2 text-xs text-slate-500">{desc}</div>
      ) : null}

      {children}
    </label>
  );
}

export default function RagConfigPage({ onSaved }) {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState("");

  async function load() {
    setLoading(true);

    try {
      const data = await getRagConfig();
      setConfig(data);
      setMsg("");
    } catch (error) {
      setMsg(normalizeError(error, "读取配置失败"));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  function updateConfig(key, value) {
    setConfig((oldConfig) => ({
      ...oldConfig,
      [key]: value,
    }));
  }

  async function submit() {
    setLoading(true);

    try {
      const payload = {
        ...config,
        chunk_size: Number(config.chunk_size),
        chunk_overlap: Number(config.chunk_overlap),
        top_k: Number(config.top_k),
        score_threshold: Number(config.score_threshold),
      };

      const saved = await saveRagConfig(payload);

      setConfig(saved);
      setMsg("RAG 配置已保存。旧文件需要重建才会应用新分块参数。");
      onSaved?.();
    } catch (error) {
      setMsg(normalizeError(error, "保存配置失败"));
    } finally {
      setLoading(false);
    }
  }

  if (!config) {
    return (
      <div className="card p-6 text-slate-500">
        {loading ? "正在读取配置……" : msg || "未读取到配置"}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">RAG 参数配置</h1>
        <p className="mt-2 text-slate-500">
          配置保存在后端 storage/metadata/rag_config.json。
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="card p-6 xl:col-span-2">
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            <Field label="分块策略" desc="决定 PDF 文本如何切成 chunk。">
              <select
                className="input"
                value={config.chunk_strategy}
                onChange={(event) =>
                  updateConfig("chunk_strategy", event.target.value)
                }
              >
                {chunkStrategyOptions.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="默认 Top K" desc="问答和检索默认召回数。">
              <input
                className="input"
                type="number"
                min="1"
                max="50"
                value={config.top_k}
                onChange={(event) => updateConfig("top_k", event.target.value)}
              />
            </Field>

            <Field label="chunk_size" desc="每个 chunk 的目标字符数。">
              <input
                className="input"
                type="number"
                min="100"
                max="5000"
                value={config.chunk_size}
                onChange={(event) =>
                  updateConfig("chunk_size", event.target.value)
                }
              />
            </Field>

            <Field label="chunk_overlap" desc="相邻 chunk 的重叠字符数。">
              <input
                className="input"
                type="number"
                min="0"
                value={config.chunk_overlap}
                onChange={(event) =>
                  updateConfig("chunk_overlap", event.target.value)
                }
              />
            </Field>

            <Field
              label="score_threshold"
              desc="低于该分数的检索结果会被过滤；为避免无关命中，最低为 0.55。"
            >
              <input
                className="input"
                type="number"
                step="0.01"
                min="0.55"
                max="1"
                value={config.score_threshold}
                onChange={(event) =>
                  updateConfig("score_threshold", event.target.value)
                }
              />
            </Field>

            <Field label="OCR 语言" desc="扫描件 PDF OCR 识别语言。">
              <input
                className="input"
                value={config.ocr_lang}
                onChange={(event) =>
                  updateConfig("ocr_lang", event.target.value)
                }
                placeholder="chi_sim+eng"
              />
            </Field>
          </div>

          <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
            <label className="toggle-card">
              <input
                type="checkbox"
                checked={Boolean(config.auto_build_after_upload)}
                onChange={(event) =>
                  updateConfig("auto_build_after_upload", event.target.checked)
                }
              />
              <span>上传后自动构建</span>
            </label>

            <label className="toggle-card">
              <input
                type="checkbox"
                checked={Boolean(config.allow_llm_without_context)}
                onChange={(event) =>
                  updateConfig(
                    "allow_llm_without_context",
                    event.target.checked
                  )
                }
              />
              <span>无知识库时直接问模型</span>
            </label>

            <label className="toggle-card">
              <input
                type="checkbox"
                checked={Boolean(config.ocr_enabled)}
                onChange={(event) =>
                  updateConfig("ocr_enabled", event.target.checked)
                }
              />
              <span>启用 OCR</span>
            </label>
          </div>

          <div className="mt-6 flex gap-3">
            <button
              className="btn-primary"
              onClick={submit}
              disabled={loading}
            >
              {loading ? "保存中……" : "保存配置"}
            </button>

            <button className="btn-secondary" onClick={load}>
              重新读取
            </button>
          </div>

          {msg ? (
            <div className="mt-5 rounded-2xl bg-slate-50 p-4 text-sm text-slate-700">
              {msg}
            </div>
          ) : null}
        </div>

        <div className="card p-6 text-sm leading-7 text-slate-600">
          <h2 className="mb-3 text-lg font-bold text-slate-900">说明</h2>

          <p>
            <b>recursive</b> 推荐用于多数制度文件。
          </p>

          <p>
            <b>fixed</b> 稳定但可能切断语义。
          </p>

          <p>
            <b>paragraph</b> 适合格式规范文档。
          </p>

          <p>
            <b>page</b> 保留页码来源清晰。
          </p>

          <p>
            <b>top k</b> 系统从向量库里最多取回多少个最相关的 chunk 给大模型参考。
          </p>

          <p>
            <b>chunk size</b> 每个文本块大约包含多少字符。
          </p>

          <p>
            <b>chunk overlap</b> 相邻两个 chunk 之间重复保留多少字符。
          </p>

          <p>
            <b>score threshold</b>检索结果达到多少相似度才算“有效命中”。
          </p>

          <p>
            <b>OCR 语言</b> chi_sim-简体中文 eng-英文
          </p>

        </div>
      </div>
    </div>
  );
}
