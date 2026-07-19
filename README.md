# 公交领域 RAG 智能问答系统

一个面向公交业务文档与运营数据的本地化 RAG 问答系统。项目采用前后端分离架构，支持文档上传、文本解析、分块、向量化入库、检索测试、向量库管理和基于大模型的问答。

## 作者

* 自动推理与认知重庆市重点实验室

## 项目预览

![系统界面](./images/init.png)
![问答界面](./images/cba172f23b2c6eca1613994fa221f8e0.png)

## 功能特性

* 支持上传 PDF、TXT、Markdown、Word、CSV、Excel 文件
* 支持 PDF 文本解析和 OCR 识别
* 支持多种文本分块策略：固定长度、递归、段落、按页
* 支持本地 Simple 向量索引和 Chroma 向量数据库
* 支持向量库统计、查看、删除、清空和重建
* 支持检索测试，可查看命中文件、页码、chunk 和相似度
* 支持 OpenAI-compatible API，例如 DeepSeek、通义千问、讯飞星辰 MaaS、OpenAI
* 支持 Ollama 本地大模型
* 前端提供文件管理、RAG 配置、向量库管理、检索测试和问答页面

## 技术栈

### 后端

* Python
* FastAPI
* Uvicorn
* Sentence Transformers
* ChromaDB
* NumPy / Pandas
* PyPDF / pdf2image / pytesseract
* OpenAI-compatible API SDK

### 前端

* React
* Vite
* Axios
* Tailwind CSS
* lucide-react

## 项目结构

```text
bus-rag/
├─ backend/
│  ├─ main.py
│  ├─ core/
│  │  ├─ config.py
│  │  └─ schemas.py
│  ├─ services/
│  │  ├─ document_loader.py
│  │  ├─ pdf_loader.py
│  │  ├─ chunker.py
│  │  ├─ embedding_provider.py
│  │  ├─ vector_store.py
│  │  ├─ rag_service.py
│  │  └─ vector_admin_service.py
│  └─ storage/
│     ├─ uploads/
│     ├─ parsed/
│     ├─ chunks/
│     ├─ metadata/
│     └─ vector_db/
├─ frontend/
│  ├─ src/
│  ├─ package.json
│  └─ vite.config.js
├─ images/
├─ requirements.txt
├─ .env.example
└─ README.md
```

## 环境要求

* Python 3.10+
* Node.js 18+
* npm
* 可选：Ollama
* 可选：Tesseract OCR
* 可选：Poppler

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/你的用户名/bus-rag.git
cd bus-rag
```

### 2. 创建并激活 Python 环境

使用 Conda：

```bash
conda create -n rag python=3.11 -y
conda activate rag
```

或者使用 venv：con

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. 安装后端依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

复制环境变量模板：

```bash
copy .env.example backend\.env
```

Linux / macOS：

```bash
cp .env.example backend/.env
```

然后根据自己的模型服务修改 `backend/.env`。

### 5. 启动后端服务

```bash
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

后端接口文档：

```text
http://127.0.0.1:8001/docs
```

健康检查接口：

```text
http://127.0.0.1:8001/api/health
```

### 6. 启动前端服务

新开一个终端：

```bash
cd frontend
npm install
npm run dev
```

前端访问地址：

```text
http://localhost:5173
```

## 大模型配置

项目支持两种模型调用方式：

1. OpenAI-compatible API
2. Ollama 本地模型

### 方式一：使用 API 模型

以 DeepSeek 为例：

```env
LLM_MODE=api
LLM_API_BASE=https://api.deepseek.com
LLM_API_KEY=你的_API_KEY
LLM_MODEL=deepseek-chat
```

以通义千问兼容模式为例：

```env
LLM_MODE=api
LLM_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_API_KEY=你的_API_KEY
LLM_MODEL=qwen-plus
```

以讯飞星辰 MaaS 为例：

```env
LLM_MODE=api
LLM_API_BASE=https://maas-api.cn-huabei-1.xf-yun.com/v2
LLM_API_KEY=你的_API_KEY
LLM_MODEL=你的模型ID
```

### 方式二：使用 Ollama 本地模型

安装 Ollama 后拉取模型：

```bash
ollama pull qwen2.5:7b
```

启动 Ollama：

```bash
ollama serve
```

修改 `backend/.env`：

```env
LLM_MODE=ollama
LOCAL_LLM_BASE=http://127.0.0.1:11434
LOCAL_LLM_MODEL=qwen2.5:7b
```

## 向量库配置

默认使用 Simple 本地向量索引：

```env
VECTOR_STORE=simple
```

如果希望使用 Chroma：

```env
VECTOR_STORE=chroma
CHROMA_COLLECTION=bus_pdf_rag
```

默认嵌入模型：

```env
EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5
```

首次运行时会自动下载模型，请保持网络可用。

## OCR 配置

如果需要识别扫描版 PDF，需要安装：

* Tesseract OCR
* Poppler

Windows 示例配置：

```env
OCR_ENABLED=true
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
POPPLER_PATH=C:\Users\DELL\.conda\envs\rag\Library\bin
OCR_LANG=chi_sim+eng
```

如果不需要 OCR，可以关闭：

```env
OCR_ENABLED=false
```

## 使用流程

1. 启动后端和前端
2. 进入“RAG 配置”页面，设置分块策略、chunk 大小、重叠长度、Top K 和阈值
3. 进入“知识文件”页面，上传 PDF、Word、CSV、Excel、TXT 或 Markdown 文件
4. 如果开启自动入库，系统会自动完成解析、分块和向量入库
5. 如果关闭自动入库，可以手动执行解析、分块和入库
6. 进入“检索测试”页面，查看向量召回结果
7. 进入“RAG 问答”页面，基于上传知识文件进行问答
8. 进入“向量库管理”页面，查看、删除、清空或重建向量数据

## 主要接口

### 系统状态

```http
GET /api/health
GET /api/stats
```

### RAG 配置

```http
GET /api/rag/config
POST /api/rag/config
```

### 文件管理

```http
GET /api/files
POST /api/files/upload
POST /api/files/{file_id}/parse
POST /api/files/{file_id}/chunk
POST /api/files/{file_id}/index
POST /api/files/{file_id}/rebuild
GET /api/files/{file_id}/chunks
DELETE /api/files/{file_id}
```

### 检索与问答

```http
POST /api/search
POST /api/chat
```

### 向量库管理

```http
GET /api/vector-store/stats
GET /api/vector-store/items
DELETE /api/vector-store/files/{file_id}
DELETE /api/vector-store/chunks/{chunk_id}
DELETE /api/vector-store/clear
POST /api/vector-store/rebuild
```

## 前端环境变量

如果后端不是运行在默认地址，可以在 `frontend/.env.local` 中配置：

```env
VITE_API_BASE_URL=http://127.0.0.1:8001
```

## GitHub 上传注意事项

请不要提交以下内容：

* `backend/.env`
* API Key
* `frontend/node_modules/`
* `backend/__pycache__/`
* `backend/storage/uploads/` 中的真实上传文件
* `backend/storage/parsed/` 中的解析结果
* `backend/storage/chunks/` 中的分块结果
* `backend/storage/vector_db/` 中的本地向量库文件

建议只保留各个 storage 子目录中的 `.gitkeep` 文件，用来维持目录结构。

## 常见问题

### 1. 前端提示后端未连接

确认后端是否已经启动：

```bash
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

并访问：

```text
http://127.0.0.1:8001/api/health
```

### 2. 首次嵌入模型下载很慢

`BAAI/bge-small-zh-v1.5` 首次运行需要下载。可以提前配置 Hugging Face 镜像，或者换成本地已缓存的模型路径。

### 3. OCR 不生效

请检查：

* 是否安装 Tesseract OCR
* 是否安装 Poppler
* `TESSERACT_CMD` 路径是否正确
* `POPPLER_PATH` 路径是否正确
* `OCR_LANG` 是否安装了对应语言包

### 4. 检索不到结果

可以检查：

* 文件是否已经成功入库
* 向量库中是否有 chunk
* `score_threshold` 是否设置过高
* 问题是否与上传文件内容相关
* 嵌入模型是否正常加载

## 说明

本项目主要用于公交领域 RAG 问答系统的学习、实验和二次开发。实际部署时，请根据业务数据安全要求配置鉴权、日志、文件访问权限和模型服务。
