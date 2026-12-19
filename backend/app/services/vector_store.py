import threading

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import settings


class VectorStore:
    def __init__(self) -> None:
        self._model: SentenceTransformer | None = None
        self._index: faiss.IndexIDMap2 | None = None
        self._lock = threading.RLock()

    def _get_model(self) -> SentenceTransformer:
        with self._lock:
            if self._model is None:
                self._model = SentenceTransformer(settings.embedding_model)
            return self._model

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        with self._lock:
            embeddings = self._get_model().encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return np.asarray(embeddings, dtype=np.float32)

    def add_vectors(self, chunk_ids: list[int], vectors: np.ndarray) -> None:
        if not chunk_ids:
            return
        vectors = np.ascontiguousarray(vectors, dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[0] != len(chunk_ids):
            raise ValueError("Each chunk ID must have exactly one embedding vector.")

        with self._lock:
            if self._index is None:
                self._index = faiss.IndexIDMap2(faiss.IndexFlatIP(vectors.shape[1]))
            if self._index.d != vectors.shape[1]:
                raise ValueError("Embedding dimensions do not match the existing FAISS index.")
            self._index.add_with_ids(
                vectors,
                np.asarray(chunk_ids, dtype=np.int64),
            )

    def search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        with self._lock:
            if self._index is None or self._index.ntotal == 0:
                return []
        query_vector = self.embed_texts([query])
        with self._lock:
            if self._index is None or self._index.ntotal == 0:
                return []
            scores, ids = self._index.search(
                np.ascontiguousarray(query_vector, dtype=np.float32),
                min(top_k, self._index.ntotal),
            )
        return [
            (int(chunk_id), float(score))
            for chunk_id, score in zip(ids[0], scores[0], strict=True)
            if chunk_id >= 0
        ]

    def remove_vectors(self, chunk_ids: list[int]) -> None:
        if not chunk_ids:
            return
        with self._lock:
            if self._index is not None:
                self._index.remove_ids(np.asarray(chunk_ids, dtype=np.int64))

    def rebuild(self, records: list[tuple[int, bytes, str]]) -> None:
        if not records:
            with self._lock:
                self._index = None
            return

        model_names = {model_name for _, _, model_name in records}
        if model_names != {settings.embedding_model}:
            raise RuntimeError(
                "Stored embeddings use a different model. Re-embed the documents "
                "before changing EMBEDDING_MODEL."
            )
        vectors = np.vstack(
            [
                np.frombuffer(embedding, dtype=np.float32)
                for _, embedding, _ in records
            ]
        )
        ids = np.asarray([chunk_id for chunk_id, _, _ in records], dtype=np.int64)
        rebuilt = faiss.IndexIDMap2(faiss.IndexFlatIP(vectors.shape[1]))
        rebuilt.add_with_ids(np.ascontiguousarray(vectors), ids)
        with self._lock:
            self._index = rebuilt


_vector_store = VectorStore()


def get_vector_store() -> VectorStore:
    return _vector_store
