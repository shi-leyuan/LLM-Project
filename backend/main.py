from fastapi import FastAPI, UploadFile, File, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from services.transit_db_service import init_transit_db, transit_stats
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
from services.transit_import_service import import_transit_file
from services.metadata_store import load_files, upsert_file
from services.transit_db_service import get_conn
from services.transit_query_service import get_line_stops, format_line_stops_answer
from services.transit_travel_service import estimate_transit_travel, format_travel_answer
from services.conversation_service import delete_conversation


app = FastAPI(title="公交大模型 RAG 系统", version="3.0.0")
init_transit_db()

@app.get("/api/transit/stats")
def get_transit_stats():
    return transit_stats()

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
    return ask_question(
        question=req.question,
        top_k=req.top_k,
        conversation_id=req.conversation_id,
    )


@app.delete("/api/conversations/{conversation_id}")
def delete_chat_conversation(conversation_id: str):
    return {"deleted": delete_conversation(conversation_id)}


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

@app.post("/api/transit/import/{file_id}")
def import_transit_file_api(file_id: str):
    files = load_files()

    if file_id not in files:
        raise HTTPException(status_code=404, detail="文件不存在。")

    meta = files[file_id]

    source_path = meta.get("source_path") or meta.get("pdf_path")

    if not source_path:
        raise HTTPException(status_code=400, detail="文件缺少 source_path。")

    try:
        result = import_transit_file(file_id, source_path)

        meta["transit_type"] = result.get("type")
        meta["transit_import_result"] = result

        upsert_file(file_id, meta)

        return {
            "message": "公交结构化数据导入完成。",
            "result": result,
        }

    except Exception as exc:
        meta["transit_type"] = "failed"
        meta["transit_import_error"] = str(exc)

        upsert_file(file_id, meta)

        raise HTTPException(status_code=500, detail=f"导入失败：{exc}")
    
@app.get("/api/transit/stops/sample")
def sample_bus_stops(limit: int = 20):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT line_no, direction, stop_no, stop_name, lng, lat
            FROM bus_stops
            ORDER BY line_no, direction, stop_no
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return {
        "items": [dict(row) for row in rows]
    }


@app.get("/api/transit/rides/sample")
def sample_ride_records(limit: int = 20):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT 
                card_id,
                board_time,
                board_station,
                direction,
                line_no,
                alight_station,
                alight_time,
                travel_time_text,
                travel_time_seconds,
                stop_count
            FROM ride_records
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return {
        "items": [dict(row) for row in rows]
    }

@app.get("/api/transit/lines/{line_no}/stops")
def query_line_stops(line_no: str, direction: int | None = None):
    result = get_line_stops(line_no=line_no, direction=direction)

    return {
        "answer": format_line_stops_answer(result),
        "data": result,
    }


@app.get("/api/transit/travel")
def query_transit_travel(origin: str, destination: str):
    result = estimate_transit_travel(origin, destination)

    return {
        "answer": format_travel_answer(result),
        "data": result,
    }
