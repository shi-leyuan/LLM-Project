import json
from typing import Dict, List, Optional
import numpy as np
from core.config import VECTOR_DIR, settings


class BaseVectorStore:
    def add_chunks(self, chunks: List[Dict], embeddings: List[List[float]]) -> None:
        raise NotImplementedError

    def search(self, query_embedding: List[float], top_k: int) -> List[Dict]:
        raise NotImplementedError

    def delete_by_file(self, file_id: str) -> None:
        raise NotImplementedError

    def delete_by_chunk(self, chunk_id: str) -> None:
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError

    def count(self, file_id: Optional[str] = None) -> int:
        raise NotImplementedError

    def list_items(self, file_id: Optional[str] = None, limit: int = 100, offset: int = 0) -> Dict:
        raise NotImplementedError

class ChromaVectorStore(BaseVectorStore):
    def __init__(self) -> None:
        import chromadb
        from chromadb.config import Settings

        self.client = chromadb.PersistentClient(
            path=str(VECTOR_DIR / "chroma"),
            settings=Settings(anonymized_telemetry=False),
        )

        self.collection = self.client.get_or_create_collection(
            name=settings.CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: List[Dict], embeddings: List[List[float]]) -> None:
        if not chunks:
            return

        self.collection.add(
            ids=[c["chunk_id"] for c in chunks],
            embeddings=embeddings,
            documents=[c["text"] for c in chunks],
            metadatas=[
                {
                    "file_id": c["file_id"],
                    "file_name": c["file_name"],
                    "page": c.get("page", 0),
                    "chunk_id": c["chunk_id"],
                    "chunk_index": c.get("chunk_index", 0),
                    "strategy": c.get("strategy", ""),
                }
                for c in chunks
            ],
        )

    def search(self, query_embedding: List[float], top_k: int) -> List[Dict]:
        if self.count() == 0:
            return []

        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
        )

        rows = []

        ids = result.get("ids", [[]])[0]
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        for chunk_id, doc, meta, distance in zip(ids, docs, metas, distances):
            score = 1.0 - float(distance)

            rows.append(
                {
                    "chunk_id": meta.get("chunk_id", chunk_id),
                    "file_id": meta.get("file_id", ""),
                    "file_name": meta.get("file_name", ""),
                    "page": int(meta.get("page", 0) or 0),
                    "chunk_index": int(meta.get("chunk_index", 0) or 0),
                    "strategy": meta.get("strategy", ""),
                    "score": score,
                    "text": doc or "",
                }
            )

        return rows

    def delete_by_file(self, file_id: str) -> None:
        if not file_id:
            return

        if self.count() == 0:
            return

        self.collection.delete(where={"file_id": file_id})

    def delete_by_chunk(self, chunk_id: str) -> None:
        if not chunk_id:
            return

        self.collection.delete(ids=[chunk_id])

    def clear(self) -> None:
        result = self.collection.get(include=[])

        ids = result.get("ids") or []

        if ids:
            self.collection.delete(ids=ids)

    def count(self, file_id: Optional[str] = None) -> int:
        if not file_id:
            return self.collection.count()

        result = self.collection.get(
            where={"file_id": file_id},
            include=[],
        )

        ids = result.get("ids") or []
        return len(ids)

    @staticmethod
    def _to_list(value):
        if value is None:
            return []

        if hasattr(value, "tolist"):
            return value.tolist()

        return value

    def list_items(
        self,
        file_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict:
        where = {"file_id": file_id} if file_id else None

        if where:
            result = self.collection.get(
                where=where,
                limit=limit,
                offset=offset,
                include=["documents", "metadatas", "embeddings"],
            )
        else:
            result = self.collection.get(
                limit=limit,
                offset=offset,
                include=["documents", "metadatas", "embeddings"],
            )

        ids = self._to_list(result.get("ids"))
        documents = self._to_list(result.get("documents"))
        metadatas = self._to_list(result.get("metadatas"))
        embeddings = self._to_list(result.get("embeddings"))

        rows = []

        for i, item_id in enumerate(ids):
            metadata = metadatas[i] if i < len(metadatas) else {}
            document = documents[i] if i < len(documents) else ""
            embedding = embeddings[i] if i < len(embeddings) else []

            text = document or ""

            rows.append(
                {
                    "chunk_id": metadata.get("chunk_id", item_id),
                    "file_id": metadata.get("file_id", ""),
                    "file_name": metadata.get("file_name", ""),
                    "page": int(metadata.get("page", 0) or 0),
                    "chunk_index": int(metadata.get("chunk_index", 0) or 0),
                    "strategy": metadata.get("strategy", ""),
                    "text": text,
                    "text_preview": text[:180],
                    "vector_dim": len(embedding) if embedding is not None else 0,
                }
            )

        return {
            "items": rows,
            "total": self.count(file_id=file_id),
        }

class SimpleVectorStore(BaseVectorStore):
    def __init__(self) -> None:
        self.path = VECTOR_DIR / "simple_store.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(json.dumps({"items": []}, ensure_ascii=False), encoding="utf-8")

    def _load(self) -> Dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {"items": []}

    def _save(self, data: Dict) -> None:
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_chunks(self, chunks: List[Dict], embeddings: List[List[float]]) -> None:
        data = self._load()
        old_ids = {c["chunk_id"] for c in chunks}
        data["items"] = [x for x in data.get("items", []) if x["chunk_id"] not in old_ids]
        for chunk, emb in zip(chunks, embeddings):
            data["items"].append({**chunk, "embedding": emb})
        self._save(data)

    def search(self, query_embedding: List[float], top_k: int) -> List[Dict]:
        data = self._load()
        items = data.get("items", [])
        if not items:
            return []
        q = np.asarray(query_embedding, dtype="float32")
        rows = []
        for item in items:
            v = np.asarray(item["embedding"], dtype="float32")
            score = float(np.dot(q, v) / ((np.linalg.norm(q) * np.linalg.norm(v)) + 1e-12))
            rows.append({
                "chunk_id": item["chunk_id"],
                "file_id": item["file_id"],
                "file_name": item["file_name"],
                "page": int(item.get("page", 0) or 0),
                "chunk_index": int(item.get("chunk_index", 0) or 0),
                "strategy": item.get("strategy", ""),
                "score": score,
                "text": item["text"],
            })
        rows.sort(key=lambda x: x["score"], reverse=True)
        return rows[:top_k]

    def delete_by_file(self, file_id: str) -> None:
        data = self._load()
        data["items"] = [x for x in data.get("items", []) if x.get("file_id") != file_id]
        self._save(data)

    def delete_by_chunk(self, chunk_id: str) -> None:
        data = self._load()
        data["items"] = [x for x in data.get("items", []) if x.get("chunk_id") != chunk_id]
        self._save(data)

    def clear(self) -> None:
        self._save({"items": []})

    def count(self, file_id: Optional[str] = None) -> int:
        items = self._load().get("items", [])

        if file_id:
            items = [x for x in items if x.get("file_id") == file_id]

        return len(items)
    

    def list_items(self, file_id: Optional[str] = None, limit: int = 100, offset: int = 0) -> Dict:
        items = self._load().get("items", [])
        if file_id:
            items = [x for x in items if x.get("file_id") == file_id]
        total = len(items)
        selected = items[offset: offset + limit]
        rows = []
        for item in selected:
            emb = item.get("embedding", [])
            text = item.get("text", "")
            rows.append({
                "chunk_id": item.get("chunk_id", ""),
                "file_id": item.get("file_id", ""),
                "file_name": item.get("file_name", ""),
                "page": int(item.get("page", 0) or 0),
                "chunk_index": int(item.get("chunk_index", 0) or 0),
                "strategy": item.get("strategy", ""),
                "text": text,
                "text_preview": text[:180],
                "vector_dim": len(emb) if emb else 0,
            })
        return {"items": rows, "total": total}


def get_vector_store() -> BaseVectorStore:
    if settings.VECTOR_STORE.lower() == "simple":
        return SimpleVectorStore()
    return ChromaVectorStore()
