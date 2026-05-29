from fastapi import FastAPI, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from core.schemas import (
    UploadResponse,
    FileListResponse,
    SearchRequest,
    SearchResponse,
    ChatRequest,
    ChatResponse,
    HealthResponse,
    RAGConfig,
    VectorItemsResponse,
    VectorStatsResponse,
)
from services.file_service import (
    upload_document,
    get_files,
    remove_file,
    build_file_knowledge,
    parse_file,
    chunk_file,
    index_file,
    load_file_chunks,
)
from services.rag_service import search, ask_question
from services.rag_config_service import get_rag_config, save_rag_config
from services.vector_admin_service import (
    vector_stats,
    list_vector_items,
    delete_file_vectors,
    delete_chunk_vector,
    clear_vector_store,
    rebuild_all_vectors,
)

app = FastAPI(title="公交大模型 RAG 系统", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health():
    return {
        "status": "ok",
        "vector_store": settings.VECTOR_STORE,
        "llm_mode": settings.LLM_MODE,
        "embedding_model": settings.EMBEDDING_MODEL,
    }


@app.get("/api/rag/config", response_model=RAGConfig)
def read_rag_config():
    return get_rag_config()


@app.post("/api/rag/config", response_model=RAGConfig)
def update_rag_config(config: RAGConfig):
    return save_rag_config(config.model_dump())


@app.get("/api/files", response_model=FileListResponse)
def list_uploaded_files():
    return {"files": get_files()}


@app.post("/api/files/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    meta = await upload_document(file)
    auto = get_rag_config().get("auto_build_after_upload", True)

    return {
        "file": meta,
        "message": "文件已上传并自动完成解析、分块、向量入库。" if auto else "文件已上传，请手动执行解析、分块和向量入库。",
    }


@app.post("/api/files/{file_id}/parse")
def parse_file_api(file_id: str):
    return {"file": parse_file(file_id), "message": "文件已完成文本解析。"}


@app.post("/api/files/{file_id}/chunk")
def chunk_file_api(file_id: str):
    return {"file": chunk_file(file_id), "message": "文件已按当前 RAG 配置完成分块并持久化。"}


@app.post("/api/files/{file_id}/index")
def index_file_api(file_id: str):
    return {"file": index_file(file_id), "message": "文件 chunks 已向量化并写入向量库。"}


@app.post("/api/files/{file_id}/rebuild")
def rebuild_file(file_id: str):
    meta = build_file_knowledge(file_id)
    return {"file": meta, "message": "文件知识已使用当前 RAG 配置重新构建。"}


@app.get("/api/files/{file_id}/chunks")
def file_chunks(file_id: str):
    chunks = load_file_chunks(file_id)
    return {"file_id": file_id, "chunks": chunks, "total": len(chunks)}


@app.delete("/api/files/{file_id}")
def delete_file(file_id: str):
    remove_file(file_id)
    return {"message": "文件、解析结果、分块结果及其对应向量知识已删除。"}


@app.get("/api/vector-store/stats", response_model=VectorStatsResponse)
def vector_store_stats():
    return vector_stats()


@app.get("/api/vector-store/items", response_model=VectorItemsResponse)
def vector_store_items(
    file_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    return list_vector_items(file_id=file_id, limit=limit, offset=offset)


@app.delete("/api/vector-store/files/{file_id}")
def delete_vectors_by_file(file_id: str):
    return delete_file_vectors(file_id)


@app.delete("/api/vector-store/chunks/{chunk_id}")
def delete_vector_chunk(chunk_id: str):
    return delete_chunk_vector(chunk_id)


@app.delete("/api/vector-store/clear")
def clear_vectors():
    return clear_vector_store()


@app.post("/api/vector-store/rebuild")
def rebuild_vectors():
    return rebuild_all_vectors()


@app.post("/api/search", response_model=SearchResponse)
def search_api(req: SearchRequest):
    results = search(question=req.question, top_k=req.top_k)
    return {"question": req.question, "results": results}


@app.post("/api/chat", response_model=ChatResponse)
def chat_api(req: ChatRequest):
    return ask_question(question=req.question, top_k=req.top_k)


# 兼容旧前端 /api/stats。
@app.get("/api/stats")
def stats():
    vstats = vector_stats()
    return {
        "files": len(get_files()),
        "vectors": vstats["total_vectors"],
        "chunks": vstats["total_chunks"],
        "vector_store": settings.VECTOR_STORE,
        "llm_mode": settings.LLM_MODE,
        "model": settings.LLM_MODEL if settings.LLM_MODE.lower() == "api" else settings.LOCAL_LLM_MODEL,
    }
