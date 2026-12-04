"""FAISS 索引、增量更新与混合检索。"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from rank_bm25 import BM25Okapi

from ..config import Settings, get_settings


@dataclass
class RetrievalResult:
    document: Document
    vector_score: float
    bm25_score: float
    final_score: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.document.metadata.get("source", "unknown"),
            "chunk_index": self.document.metadata.get("chunk_index"),
            "version": self.document.metadata.get("version", ""),
            "effective_date": self.document.metadata.get("effective_date", ""),
            "score": round(self.final_score, 4),
            "vector_score": round(self.vector_score, 4),
            "bm25_score": round(self.bm25_score, 4),
            "text": self.document.page_content,
        }


def tokenize(text: str) -> list[str]:
    """中文按字、英文数字按词切分，避免额外分词依赖。"""
    return re.findall(r"[\u4e00-\u9fff]|[a-z0-9_-]+", text.lower())


def _stable_id(source: str, chunk_index: int, content: str) -> str:
    raw = f"{source}::{chunk_index}::{content[:120]}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def _matches_filters(metadata: dict[str, Any], filters: dict[str, Any] | None) -> bool:
    if not filters:
        return True
    for key, expected in filters.items():
        actual = metadata.get(key, "")
        if key == "acl" and isinstance(expected, (list, tuple, set)):
            if actual not in set(expected) | {"public", "*"}:
                return False
        elif isinstance(expected, (list, tuple, set)):
            if actual not in expected:
                return False
        elif actual != expected:
            return False
    return True


class RAGStore:
    def __init__(self, index_dir: Path, embeddings: Embeddings, settings: Settings | None = None) -> None:
        self.index_dir = Path(index_dir)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.faiss_dir = self.index_dir / "faiss"
        self.manifest_path = self.index_dir / "manifest.json"
        self.chunks_path = self.index_dir / "chunks.json"
        self.embeddings = embeddings
        self.settings = settings or get_settings()
        self._store: FAISS | None = None
        self._chunks: list[dict[str, Any]] = []
        self._bm25: BM25Okapi | None = None

    # ---------- 持久化 ----------

    def _load_manifest(self) -> dict[str, Any]:
        if not self.manifest_path.exists():
            return {"sources": {}, "updated_at": ""}
        try:
            return json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"sources": {}, "updated_at": ""}

    def _save_manifest(self, manifest: dict[str, Any]) -> None:
        manifest["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _load_chunks(self) -> list[dict[str, Any]]:
        if not self.chunks_path.exists():
            return []
        try:
            data = json.loads(self.chunks_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save_chunks(self) -> None:
        self.chunks_path.write_text(
            json.dumps(self._chunks, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _ensure_loaded(self) -> bool:
        if self._store is not None:
            return True
        if not self.faiss_dir.exists():
            return False
        self._store = FAISS.load_local(
            str(self.faiss_dir),
            self.embeddings,
            allow_dangerous_deserialization=True,
        )
        self._chunks = self._load_chunks()
        self._rebuild_bm25()
        return True

    def _rebuild_bm25(self) -> None:
        corpus = [tokenize(chunk.get("text", "")) for chunk in self._chunks]
        self._bm25 = BM25Okapi(corpus) if corpus else None

    # ---------- 入库与增量更新 ----------

    def build(self, documents: list[Document], *, rebuild: bool = False) -> dict[str, Any]:
        if rebuild:
            self._store = None
            self._chunks = []
            self._bm25 = None
            if self.faiss_dir.exists():
                import shutil

                shutil.rmtree(self.faiss_dir)
            for path in (self.manifest_path, self.chunks_path):
                if path.exists():
                    path.unlink()

        manifest = self._load_manifest()
        existing_sources: dict[str, Any] = manifest.get("sources", {})
        grouped: dict[str, list[Document]] = {}
        for doc in documents:
            grouped.setdefault(str(doc.metadata.get("source", "unknown")), []).append(doc)

        changed: dict[str, list[Document]] = {}
        for source, docs in grouped.items():
            current_hash = str(docs[0].metadata.get("source_hash", ""))
            if existing_sources.get(source, {}).get("hash") != current_hash:
                changed[source] = docs

        removed = [source for source in existing_sources if source not in grouped]
        if not changed and not removed and self._ensure_loaded():
            return {"added": 0, "updated": 0, "removed": 0, "total_chunks": len(self._chunks)}

        self._ensure_loaded()
        stale_ids: list[str] = []
        for source in list(changed) + removed:
            stale_ids.extend(existing_sources.get(source, {}).get("ids", []))

        if self._store is not None and stale_ids:
            try:
                self._store.delete(stale_ids)
            except Exception:  # noqa: BLE001
                self._store = None
                self._chunks = []

        new_chunks: list[dict[str, Any]] = []
        for source, docs in changed.items():
            ids: list[str] = []
            for doc in docs:
                chunk_id = _stable_id(source, int(doc.metadata.get("chunk_index", 0)), doc.page_content)
                metadata = dict(doc.metadata)
                metadata["chunk_id"] = chunk_id
                doc.metadata = metadata
                ids.append(chunk_id)
                new_chunks.append(
                    {"id": chunk_id, "text": doc.page_content, "metadata": metadata}
                )
            existing_sources[source] = {
                "hash": str(docs[0].metadata.get("source_hash", "")),
                "ids": ids,
                "chunks": len(docs),
            }

        for source in removed:
            existing_sources.pop(source, None)

        if new_chunks:
            new_docs = [Document(page_content=c["text"], metadata=c["metadata"]) for c in new_chunks]
            ids = [c["id"] for c in new_chunks]
            if self._store is None:
                self._store = FAISS.from_documents(new_docs, self.embeddings, ids=ids)
            else:
                self._store.add_documents(new_docs, ids=ids)

        removed_ids = set(stale_ids)
        self._chunks = [c for c in self._chunks if c.get("id") not in removed_ids] + new_chunks
        self._rebuild_bm25()

        if self._store is not None:
            self._store.save_local(str(self.faiss_dir))
        manifest["sources"] = existing_sources
        self._save_manifest(manifest)
        self._save_chunks()

        return {
            "added": sum(len(docs) for docs in changed.values()),
            "updated": len(changed),
            "removed": len(removed),
            "total_chunks": len(self._chunks),
        }

    # ---------- 检索 ----------

    def search(
        self,
        query: str,
        *,
        k: int | None = None,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievalResult]:
        if not self._ensure_loaded() or self._store is None:
            return []
        k = k or self.settings.retrieval_k
        allowed = {
            chunk.get("id")
            for chunk in self._chunks
            if _matches_filters(chunk.get("metadata", {}), filters)
        }
        if not allowed:
            return []

        candidates = self._store.similarity_search_with_score(query, k=max(k * 4, 20))
        vector_scores: dict[str, float] = {}
        for doc, distance in candidates:
            chunk_id = doc.metadata.get("chunk_id")
            if chunk_id in allowed:
                vector_scores[chunk_id] = 1.0 / (1.0 + max(float(distance), 0.0))

        bm25_scores: dict[str, float] = {}
        if self.settings.use_hybrid and self._bm25 is not None:
            query_tokens = tokenize(query)
            raw_scores = self._bm25.get_scores(query_tokens)
            peak = max(raw_scores) if len(raw_scores) else 0.0
            for chunk, score in zip(self._chunks, raw_scores):
                chunk_id = chunk.get("id")
                if chunk_id in allowed and peak > 0:
                    bm25_scores[chunk_id] = float(score) / float(peak)

        weight = self.settings.bm25_weight if self.settings.use_hybrid else 0.0
        results: list[RetrievalResult] = []
        for chunk in self._chunks:
            chunk_id = chunk.get("id")
            if chunk_id not in allowed or chunk_id not in vector_scores:
                continue
            vector = vector_scores[chunk_id]
            bm25 = bm25_scores.get(chunk_id, 0.0)
            final = vector * (1.0 - weight) + bm25 * weight
            results.append(
                RetrievalResult(
                    document=Document(page_content=chunk["text"], metadata=chunk["metadata"]),
                    vector_score=vector,
                    bm25_score=bm25,
                    final_score=final,
                )
            )

        results.sort(key=lambda item: item.final_score, reverse=True)
        return results[:k]

    def stats(self) -> dict[str, Any]:
        manifest = self._load_manifest()
        return {
            "sources": len(manifest.get("sources", {})),
            "chunks": len(self._chunks) or len(self._load_chunks()),
            "updated_at": manifest.get("updated_at", ""),
        }
