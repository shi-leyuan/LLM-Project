from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class FileItem(BaseModel):
    file_id: str
    file_name: str
    size: int
    pages: int = 0
    chunks: int = 0
    vector_count: int = 0
    status: str
    uploaded_at: str
    updated_at: Optional[str] = None
    chunk_strategy: Optional[str] = None
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None
    error: Optional[str] = None


class FileListResponse(BaseModel):
    files: List[FileItem]


class UploadResponse(BaseModel):
    file: FileItem
    message: str


class RAGConfig(BaseModel):
    chunk_strategy: str = Field(default="recursive", pattern="^(fixed|recursive|paragraph|page)$")
    chunk_size: int = 700
    chunk_overlap: int = 120
    top_k: int = 5
    score_threshold: float = Field(default=0.55, ge=0.55, le=1.0)
    auto_build_after_upload: bool = True
    allow_llm_without_context: bool = True
    ocr_enabled: bool = False
    ocr_lang: str = "chi_sim+eng"


class SearchRequest(BaseModel):
    question: str
    top_k: Optional[int] = None


class SourceChunk(BaseModel):
    file_id: str
    file_name: str
    page: int
    chunk_id: str
    score: float = 0
    text: str
    chunk_index: Optional[int] = None
    strategy: Optional[str] = None


class SearchResponse(BaseModel):
    question: str
    results: List[SourceChunk]


class ChatRequest(BaseModel):
    question: str
    top_k: Optional[int] = None
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    question: str
    answer: str
    sources: List[SourceChunk]
    llm_mode: str
    model: str
    answer_mode: str
    message: str
    evaluation: Optional[Dict[str, Any]] = None
    conversation_id: str
    history_message_count: int = 0


class HealthResponse(BaseModel):
    status: str
    vector_store: str
    llm_mode: str
    embedding_model: str


class VectorItem(BaseModel):
    chunk_id: str
    file_id: str
    file_name: str
    page: int = 0
    chunk_index: Optional[int] = None
    text_preview: str
    text: Optional[str] = None
    vector_dim: Optional[int] = None
    strategy: Optional[str] = None


class VectorItemsResponse(BaseModel):
    items: List[VectorItem]
    total: int


class VectorStatsResponse(BaseModel):
    vector_store: str
    embedding_model: str
    total_vectors: int
    total_files: int
    indexed_files: int
    total_chunks: int
    by_file: List[Dict[str, Any]]
