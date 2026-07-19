from typing import Optional, Dict, Any
from fastapi import HTTPException
from core.config import settings
from services.metadata_store import load_files, upsert_file
from services.vector_store import get_vector_store
from services.file_service import index_file


def vector_stats() -> Dict[str, Any]:
    files = load_files()
    store = get_vector_store()
    by_file = []
    indexed_files = 0
    total_chunks = 0
    for file_id, meta in files.items():
        chunk_count = int(meta.get("chunks", 0) or 0)
        vector_count = int(meta.get("vector_count", 0) or 0)
        total_chunks += chunk_count
        if meta.get("status") == "indexed":
            indexed_files += 1
        by_file.append({
            "file_id": file_id,
            "file_name": meta.get("file_name", ""),
            "status": meta.get("status", ""),
            "chunks": chunk_count,
            "vector_count": vector_count,
            "chunk_strategy": meta.get("chunk_strategy"),
            "updated_at": meta.get("updated_at"),
        })
    return {
        "vector_store": settings.VECTOR_STORE,
        "embedding_model": settings.EMBEDDING_MODEL,
        "total_vectors": store.count(),
        "total_files": len(files),
        "indexed_files": indexed_files,
        "total_chunks": total_chunks,
        "by_file": sorted(by_file, key=lambda x: x.get("updated_at") or "", reverse=True),
    }


def list_vector_items(file_id: Optional[str] = None, limit: int = 100, offset: int = 0) -> Dict[str, Any]:
    limit = max(1, min(int(limit), 500))
    offset = max(0, int(offset))
    return get_vector_store().list_items(file_id=file_id, limit=limit, offset=offset)


def delete_file_vectors(file_id: str) -> Dict[str, Any]:
    files = load_files()
    if file_id not in files:
        raise HTTPException(status_code=404, detail="文件不存在。")
    get_vector_store().delete_by_file(file_id)
    meta = files[file_id]
    meta["vector_count"] = 0
    if meta.get("status") == "indexed":
        meta["status"] = "chunked"
    upsert_file(file_id, meta)
    return {"message": "该文件对应向量已删除。", "file": meta}


def delete_chunk_vector(chunk_id: str) -> Dict[str, Any]:
    get_vector_store().delete_by_chunk(chunk_id)
    # 文件 vector_count 根据向量库当前 items 重新粗略统计。
    files = load_files()
    for file_id, meta in files.items():
        items = get_vector_store().list_items(file_id=file_id, limit=1, offset=0)
        meta["vector_count"] = items.get("total", 0)
        if meta["vector_count"] == 0 and meta.get("status") == "indexed":
            meta["status"] = "chunked"
        upsert_file(file_id, meta)
    return {"message": "chunk 向量已删除。"}


def clear_vector_store() -> Dict[str, Any]:
    get_vector_store().clear()
    files = load_files()
    for file_id, meta in files.items():
        meta["vector_count"] = 0
        if meta.get("status") == "indexed":
            meta["status"] = "chunked"
        upsert_file(file_id, meta)
    return {"message": "向量库已清空。"}


def rebuild_all_vectors() -> Dict[str, Any]:
    files = load_files()
    rebuilt = []
    failed = []

    # Re-index each file in place.  index_file removes and replaces only that
    # file's vectors, so an interrupted rebuild cannot wipe unrelated files.
    for file_id in list(files.keys()):
        try:
            meta = index_file(file_id)
            rebuilt.append({"file_id": file_id, "file_name": meta.get("file_name", "")})
        except Exception as exc:
            failed.append({"file_id": file_id, "error": str(exc)})
    return {"message": "向量库重建完成。", "rebuilt": rebuilt, "failed": failed}
