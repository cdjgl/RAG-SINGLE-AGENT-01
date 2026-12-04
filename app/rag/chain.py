"""检索知识库并生成带出处的回答。"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from ..config import Settings, get_settings
from ..llm import build_chat_model
from ..paths import INDEX_DIR, PROMPTS_DIR
from .embeddings import build_embeddings
from .vectorstore import RAGStore, RetrievalResult

REFUSAL = "根据现有资料无法回答此问题。"


@dataclass
class AnswerResult:
    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    rejected: bool = False
    timings: dict[str, float] = field(default_factory=dict)


def load_prompt_template() -> str:
    path = PROMPTS_DIR / "rag_answer.txt"
    if not path.exists():
        raise FileNotFoundError(f"提示词模板缺失：{path}")
    return path.read_text(encoding="utf-8")


def format_context(results: list[RetrievalResult]) -> str:
    blocks: list[str] = []
    for index, result in enumerate(results, start=1):
        meta = result.document.metadata
        blocks.append(
            f"[{index}] 来源: {meta.get('source', 'unknown')} "
            f"| 版本: {meta.get('version', '')} "
            f"| 生效日期: {meta.get('effective_date', '')} "
            f"| 相似度: {result.vector_score:.3f}\n"
            f"{result.document.page_content}"
        )
    return "\n\n---\n\n".join(blocks)


class RAGChain:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        store: RAGStore | None = None,
        chat_model: BaseChatModel | None = None,
        index_dir: Path | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.store = store or RAGStore(
            index_dir or INDEX_DIR,
            build_embeddings(self.settings),
            self.settings,
        )
        self._chat_model = chat_model
        self.prompt = ChatPromptTemplate.from_template(load_prompt_template())

    @property
    def chat_model(self) -> BaseChatModel:
        if self._chat_model is None:
            self._chat_model = build_chat_model(self.settings)
        return self._chat_model

    def retrieve(
        self,
        query: str,
        *,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievalResult]:
        results = self.store.search(query, filters=filters)
        return [r for r in results if r.vector_score >= self.settings.similarity_threshold]

    def build_messages(self, query: str, results: list[RetrievalResult]):
        return self.prompt.format_messages(context=format_context(results), question=query)

    def answer(
        self,
        query: str,
        *,
        filters: dict[str, Any] | None = None,
    ) -> AnswerResult:
        started = time.perf_counter()
        results = self.retrieve(query, filters=filters)
        retrieved_at = time.perf_counter()

        if not results:
            return AnswerResult(
                answer=REFUSAL,
                sources=[],
                rejected=True,
                timings={
                    "retrieval": round(retrieved_at - started, 3),
                    "generation": 0.0,
                    "total": round(time.perf_counter() - started, 3),
                },
            )

        response = self.chat_model.invoke(self.build_messages(query, results))
        generated_at = time.perf_counter()
        return AnswerResult(
            answer=str(response.content).strip(),
            sources=[result.as_dict() for result in results],
            rejected=False,
            timings={
                "retrieval": round(retrieved_at - started, 3),
                "generation": round(generated_at - retrieved_at, 3),
                "total": round(generated_at - started, 3),
            },
        )

    def stream(self, query: str, *, filters: dict[str, Any] | None = None):
        """逐 token 输出；无依据时直接 yield 拒答文本。"""
        results = self.retrieve(query, filters=filters)
        if not results:
            yield REFUSAL
            return
        for chunk in self.chat_model.stream(self.build_messages(query, results)):
            if chunk.content:
                yield str(chunk.content)
