# 后端 RAG 管理能力说明

本版本新增：

1. `backend/storage/metadata/rag_config.json`：运行时 RAG 配置。
2. `backend/storage/chunks/{file_id}.json`：每个 PDF 的分块持久化结果。
3. 向量库管理接口：统计、列表、按文件删除、按 chunk 删除、清空、重建。
4. 文件处理分步接口：解析、分块、入库、重建。

## 关键接口

### RAG 配置

- `GET /api/rag/config`
- `POST /api/rag/config`

配置项包括：

- `chunk_strategy`: `fixed` / `recursive` / `paragraph` / `page`
- `chunk_size`
- `chunk_overlap`
- `top_k`
- `score_threshold`
- `auto_build_after_upload`
- `allow_llm_without_context`
- `ocr_enabled`
- `ocr_lang`

### 文件处理

- `POST /api/files/upload`
- `POST /api/files/{file_id}/parse`
- `POST /api/files/{file_id}/chunk`
- `POST /api/files/{file_id}/index`
- `POST /api/files/{file_id}/rebuild`
- `GET /api/files/{file_id}/chunks`
- `DELETE /api/files/{file_id}`

### 向量库管理

- `GET /api/vector-store/stats`
- `GET /api/vector-store/items?file_id=&limit=100&offset=0`
- `DELETE /api/vector-store/files/{file_id}`
- `DELETE /api/vector-store/chunks/{chunk_id}`
- `DELETE /api/vector-store/clear`
- `POST /api/vector-store/rebuild`

## 推荐使用流程

1. 在 `/api/rag/config` 设置分块策略和参数。
2. 上传 PDF。
3. 如果 `auto_build_after_upload=false`，按顺序调用 parse、chunk、index。
4. 在 `/api/files/{file_id}/chunks` 查看分块结果。
5. 在 `/api/vector-store/items` 查看向量库条目。
6. 在 `/api/chat` 进行问答。
