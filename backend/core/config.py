from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]
STORAGE_DIR = BASE_DIR / "storage"
UPLOAD_DIR = STORAGE_DIR / "uploads"
PARSED_DIR = STORAGE_DIR / "parsed"
CHUNKS_DIR = STORAGE_DIR / "chunks"
VECTOR_DIR = STORAGE_DIR / "vector_db"
METADATA_DIR = STORAGE_DIR / "metadata"
TRANSIT_DB_PATH = STORAGE_DIR / "transit_data.db"
FILES_META_PATH = METADATA_DIR / "files.json"
RAG_CONFIG_PATH = METADATA_DIR / "rag_config.json"
CONVERSATIONS_PATH = METADATA_DIR / "conversations.json"

for d in [UPLOAD_DIR, PARSED_DIR, CHUNKS_DIR, VECTOR_DIR, METADATA_DIR]:
    d.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # api | ollama
    LLM_MODE: str = "ollama"
    LLM_API_BASE: str = "https://api.deepseek.com"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "deepseek-chat"

    LOCAL_LLM_BASE: str = "http://127.0.0.1:11434"
    LOCAL_LLM_MODEL: str = "qwen2.5:7b"

    # chroma | simple
    VECTOR_STORE: str = "simple"
    CHROMA_COLLECTION: str = "bus_pdf_rag"

    EMBEDDING_MODEL: str = "BAAI/bge-small-zh-v1.5"

    # 默认值仅作为 rag_config.json 第一次生成时使用；运行时优先读 rag_config.json。
    CHUNK_STRATEGY: str = "recursive"
    CHUNK_SIZE: int = 700
    CHUNK_OVERLAP: int = 120
    TOP_K: int = 5
    SCORE_THRESHOLD: float = 0.55
    AUTO_BUILD_AFTER_UPLOAD: bool = True
    ALLOW_LLM_WITHOUT_CONTEXT: bool = True

    OCR_ENABLED: bool = False
    TESSERACT_CMD: str = ""
    POPPLER_PATH: str = ""
    OCR_LANG: str = "chi_sim+eng"

    # Server-side chat memory.  Only the latest turns are sent back to the
    # model, keeping conversation cost and prompt size bounded.
    CHAT_MEMORY_TURNS: int = 20
    CHAT_MEMORY_MAX_CHARS: int = 12000
    CHAT_HISTORY_MAX_MESSAGES: int = 40


settings = Settings()
