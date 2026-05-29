from functools import lru_cache
from typing import List
import numpy as np
from sentence_transformers import SentenceTransformer
from core.config import settings


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    return SentenceTransformer(settings.EMBEDDING_MODEL)


def embed_texts(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []
    model = get_model()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vectors, dtype="float32").tolist()


def embed_query(text: str) -> List[float]:
    return embed_texts([text])[0]
