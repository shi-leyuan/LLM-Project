import json
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List
from fastapi import UploadFile, HTTPException
from core.config import UPLOAD_DIR, PARSED_DIR, CHUNKS_DIR
from services.document_loader import extract_document_pages
from services.chunker import chunk_pages
from services.embedding_provider import embed_texts
from services.metadata_store import upsert_file, delete_file as delete_meta, load_files, list_files
from services.retrieval_service import build_embedding_text
from services.vector_store import get_vector_store
from services.rag_config_service import get_rag_config
from services.transit_import_service import import_transit_file
from services.transit_db_service import clear_transit_data_by_file


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _safe_filename(name: str) -> str:
    return Path(name).name.replace("/", "_").replace("\\", "_")


def _parsed_path(file_id: str) -> Path:
    return PARSED_DIR / f"{file_id}.json"


def _chunks_path(file_id: str) -> Path:
    return CHUNKS_DIR / f"{file_id}.json"


def _load_file_or_404(file_id: str) -> Dict:
    files = load_files()
    if file_id not in files:
        raise HTTPException(status_code=404, detail="文件不存在。")
    return files[file_id]


SUPPORTED_EXTS = {".pdf", ".txt", ".md", ".docx", ".csv", ".xlsx", ".xls"}
EMBEDDING_BATCH_SIZE = 64


async def upload_document(file: UploadFile) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空。")

    file_name = _safe_filename(file.filename)
    ext = Path(file_name).suffix.lower()

    if ext not in SUPPORTED_EXTS:
        raise HTTPException(
            status_code=400,
            detail=f"暂不支持该文件类型：{ext}。支持：PDF、Word、CSV、Excel、TXT、Markdown。",
        )

    file_id = uuid.uuid4().hex
    file_path = UPLOAD_DIR / f"{file_id}{ext}"

    with file_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    size = file_path.stat().st_size

    meta = {
        "file_id": file_id,
        "file_name": file_name,
        "file_type": ext.replace(".", ""),
        "size": size,
        "pages": 0,
        "chunks": 0,
        "vector_count": 0,
        "status": "uploaded",
        "uploaded_at": _now(),
        "updated_at": _now(),
        "source_path": str(file_path),
        "parsed_path": str(_parsed_path(file_id)),
        "chunks_path": str(_chunks_path(file_id)),
    }

    upsert_file(file_id, meta)

        # 尝试导入公交结构化数据。
    # 如果文件不是公交数据，则不影响普通 RAG 流程。
    transit_import_result = None

    if ext in {".csv", ".txt", ".xlsx", ".xls"}:
        try:
            transit_import_result = import_transit_file(file_id, file_path)

            meta["transit_type"] = transit_import_result.get("type")
            meta["transit_import_result"] = transit_import_result
            meta["updated_at"] = _now()

            upsert_file(file_id, meta)

        except Exception as exc:
            meta["transit_type"] = "failed"
            meta["transit_import_error"] = str(exc)
            meta["updated_at"] = _now()

            upsert_file(file_id, meta)

    if get_rag_config().get("auto_build_after_upload", True):
        return build_file_knowledge(file_id)

    return meta


def parse_file(file_id: str) -> Dict:
    meta = _load_file_or_404(file_id)

    source_path = Path(meta.get("source_path") or meta.get("pdf_path", ""))
    if not source_path.exists():
        raise HTTPException(status_code=404, detail="原始文件不存在。")

    ext = source_path.suffix.lower()

    try:
        pages = extract_document_pages(source_path, ext)

        if not pages:
            raise HTTPException(status_code=400, detail="未解析到有效文本内容。")

        payload = {
            "file_id": file_id,
            "file_name": meta["file_name"],
            "file_type": meta.get("file_type", ext.replace(".", "")),
            "pages": pages,
        }

        path = _parsed_path(file_id)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        meta.update({
            "pages": len(pages),
            "status": "parsed",
            "parsed_path": str(path),
            "updated_at": _now(),
            "error": None,
        })

        upsert_file(file_id, meta)
        return meta

    except HTTPException:
        raise
    except Exception as exc:
        meta.update({
            "status": "failed",
            "error": str(exc),
            "updated_at": _now(),
        })
        upsert_file(file_id, meta)
        raise HTTPException(status_code=500, detail=f"文件解析失败：{exc}")


def _load_parsed_pages(file_id: str) -> List[Dict]:
    path = _parsed_path(file_id)
    if not path.exists():
        parse_file(file_id)
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("pages", [])
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="解析结果文件损坏，请重新解析。")


def chunk_file(file_id: str) -> Dict:
    meta = _load_file_or_404(file_id)
    pages = _load_parsed_pages(file_id)
    if not pages:
        raise HTTPException(status_code=400, detail="没有可分块的解析文本。")

    config = get_rag_config()
    chunks = chunk_pages(
        file_id=file_id,
        file_name=meta["file_name"],
        pages=pages,
        chunk_size=config["chunk_size"],
        overlap=config["chunk_overlap"],
        strategy=config["chunk_strategy"],
    )
    if not chunks:
        raise HTTPException(status_code=400, detail="文本分块结果为空。")

    payload = {
        "file_id": file_id,
        "file_name": meta["file_name"],
        "config": config,
        "chunks": chunks,
    }
    path = _chunks_path(file_id)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    meta.update({
        "chunks": len(chunks),
        "status": "chunked",
        "chunks_path": str(path),
        "chunk_strategy": config["chunk_strategy"],
        "chunk_size": config["chunk_size"],
        "chunk_overlap": config["chunk_overlap"],
        "updated_at": _now(),
        "error": None,
    })
    upsert_file(file_id, meta)
    return meta


def load_file_chunks(file_id: str) -> List[Dict]:
    path = _chunks_path(file_id)
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("chunks", [])
    except json.JSONDecodeError:
        return []


def index_file(file_id: str) -> Dict:
    meta = _load_file_or_404(file_id)
    chunks = load_file_chunks(file_id)
    if not chunks:
        chunk_file(file_id)
        chunks = load_file_chunks(file_id)
    if not chunks:
        raise HTTPException(status_code=400, detail="没有可入库的 chunk。")

    try:
        store = get_vector_store()
        store.delete_by_file(file_id)
        # Source titles often contain the most useful search terms (for example,
        # a regulation name).  Keep the original chunk text for display, but add
        # the title only to the embedding input.
        # Index in bounded batches so large CSV and Excel files do not require
        # all embeddings to be held in memory at once.
        for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
            batch = chunks[start : start + EMBEDDING_BATCH_SIZE]
            embeddings = embed_texts(
                [build_embedding_text(chunk) for chunk in batch]
            )
            store.add_chunks(batch, embeddings)

        meta.update({
            "vector_count": len(chunks),
            "chunks": len(chunks),
            "status": "indexed",
            "embedding_strategy": "title_augmented_v1",
            "updated_at": _now(),
            "error": None,
        })
        upsert_file(file_id, meta)
        return meta
    except Exception as exc:
        meta.update({"status": "failed", "error": str(exc), "updated_at": _now()})
        upsert_file(file_id, meta)
        raise HTTPException(status_code=500, detail=f"向量入库失败：{exc}")


def build_file_knowledge(file_id: str) -> dict:
    parse_file(file_id)
    chunk_file(file_id)
    return index_file(file_id)


def _safe_unlink(path_value) -> None:
    if not path_value:
        return

    path = Path(path_value)

    if not path.exists():
        return

    if path.is_file():
        path.unlink()


def remove_file(file_id: str) -> None:
    files = load_files()

    if file_id not in files:
        raise HTTPException(status_code=404, detail="文件不存在。")

    meta = files[file_id]

    # 1. 删除向量库中属于该文件的向量
    get_vector_store().delete_by_file(file_id)

    # 2. 删除结构化公交数据库中的该文件数据
    clear_transit_data_by_file(file_id)

    # 3. 删除本地文件
    candidate_paths = [
        meta.get("pdf_path"),       # 兼容旧版本
        meta.get("source_path"),    # 新版本原始文件路径
        meta.get("parsed_path"),
        meta.get("chunks_path"),
        _parsed_path(file_id),
        _chunks_path(file_id),
    ]

    seen = set()

    for path in candidate_paths:
        if not path:
            continue

        path_str = str(path)

        if path_str in seen:
            continue

        seen.add(path_str)
        _safe_unlink(path_str)

    # 3. 删除文件元数据
    delete_meta(file_id)


def get_files() -> list:
    return list_files()
