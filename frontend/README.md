# 公交 RAG 前端管理台

配合后端 v3 管理接口使用的 React + Vite 前端。

## 页面

- 控制台：查看文件、chunk、向量和模型状态
- 知识文件：上传 PDF，解析、分块、入库、重建、查看 chunks、删除文件
- RAG 配置：调整 chunk_strategy、chunk_size、chunk_overlap、top_k、score_threshold、OCR 等参数
- 向量库管理：查看向量条目，按文件筛选，删除 chunk 向量，删除文件向量，清空或重建向量库
- 检索测试：仅测试向量召回
- RAG 问答：调用后端 /api/chat，展示回答模式和引用来源

## 运行

```bash
cd frontend
npm install
npm run dev
```

默认后端地址：`http://127.0.0.1:8001`。

如需修改，创建 `.env.local`：

```env
VITE_API_BASE_URL=http://127.0.0.1:8001
```
