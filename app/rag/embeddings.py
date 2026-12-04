"""Embedding 工厂与离线测试用的假向量。"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings

from ..config import Settings, get_settings
from ..paths import resolve_path


class DeterministicFakeEmbeddings(Embeddings):
    """离线测试用：基于文本哈希生成稳定向量，无网络请求。"""

    def __init__(self, size: int = 32) -> None:
        self.size = size

    def _vector(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        raw = list(digest) + list(digest)
        vector = [(raw[i] - 127.5) / 127.5 for i in range(self.size)]
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


class LocalEmbeddings(Embeddings):
    """本地 SentenceTransformer 模型。"""

    def __init__(self, model_path: str | Path) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(str(model_path))

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [vector.tolist() for vector in vectors]

    def embed_query(self, text: str) -> list[float]:
        try:
            vector = self.model.encode(
                text,
                prompt_name="query",
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
        except Exception:
            vector = self.model.encode(
                text,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
        return vector.tolist()


_LOCAL_MODEL_CACHE: dict[str, "LocalEmbeddings"] = {}


def _build_local_embeddings(settings: Settings) -> LocalEmbeddings:
    target = resolve_path(settings.embedding_local_dir)
    weights = target / "model.safetensors"
    if not weights.exists() and not (target / "pytorch_model.bin").exists():
        from modelscope import snapshot_download

        target = Path(snapshot_download(settings.embedding_model, local_dir=str(target)))
    key = str(target)
    if key not in _LOCAL_MODEL_CACHE:
        _LOCAL_MODEL_CACHE[key] = LocalEmbeddings(target)
    return _LOCAL_MODEL_CACHE[key]


def build_embeddings(settings: Settings | None = None, *, fake: bool = False) -> Embeddings:
    if fake:
        return DeterministicFakeEmbeddings()
    settings = settings or get_settings()
    if settings.embedding_backend == "local":
        return _build_local_embeddings(settings)
    if not settings.openai_api_key.strip():
        raise RuntimeError(
            "未配置 OPENAI_API_KEY，无法调用 Embedding 服务。"
            "离线测试请传入 fake=True。"
        )
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        check_embedding_ctx_length=False,
        request_timeout=60,
        max_retries=1,
    )
