"""RAG 层离线测试。"""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from app.config import Settings
from app.llm import build_fake_chat_model
from app.rag.chain import RAGChain
from app.rag.embeddings import DeterministicFakeEmbeddings
from app.rag.loaders import load_document, load_directory
from app.rag.splitters import split_documents
from app.rag.vectorstore import RAGStore

DEMO_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "demo"


def test_load_document_extracts_metadata():
    doc = load_document(DEMO_DIR / "sop.md")
    assert doc.metadata["version"] == "v2.1"
    assert doc.metadata["effective_date"] == "2026-09-01"
    assert doc.metadata["acl"] == "public"
    assert doc.metadata["source"].endswith("sop.md")
    assert doc.metadata["source_hash"]


def test_load_directory_reports_missing_files(tmp_path: Path):
    good = tmp_path / "ok.md"
    good.write_text("# 测试\n版本: v1\n\n内容。", encoding="utf-8")
    docs, failures = load_directory(tmp_path)
    assert len(docs) == 1
    assert failures == []


def test_split_documents_keeps_source_metadata():
    doc = load_document(DEMO_DIR / "sop.md")
    chunks = split_documents([doc], chunk_size=400, chunk_overlap=60)
    assert len(chunks) > 1
    assert all(chunk.metadata["source"].endswith("sop.md") for chunk in chunks)
    assert all(chunk.metadata["chunk_index"] == index for index, chunk in enumerate(chunks))


def test_fake_embeddings_are_deterministic():
    embeddings = DeterministicFakeEmbeddings()
    first = embeddings.embed_query("报销流程")
    second = embeddings.embed_query("报销流程")
    assert first == second
    assert len(first) == 32


def _build_store(tmp_path: Path, settings: Settings) -> RAGStore:
    docs, _ = load_directory(DEMO_DIR)
    chunks = split_documents(docs, chunk_size=400, chunk_overlap=60)
    store = RAGStore(tmp_path, DeterministicFakeEmbeddings(), settings)
    store.build(chunks, rebuild=True)
    return store


def test_store_incremental_build(tmp_path: Path):
    settings = Settings()
    docs, _ = load_directory(DEMO_DIR)
    chunks = split_documents(docs, chunk_size=400, chunk_overlap=60)
    store = RAGStore(tmp_path, DeterministicFakeEmbeddings(), settings)

    first = store.build(chunks, rebuild=True)
    second = store.build(chunks)
    assert first["total_chunks"] == len(chunks)
    assert second["added"] == 0
    assert second["updated"] == 0

    source = chunks[0].metadata["source"]
    changed_docs: list[Document] = []
    for chunk in chunks:
        if chunk.metadata["source"] == source:
            metadata = dict(chunk.metadata)
            metadata["source_hash"] = "changed-hash"
            changed_docs.append(
                Document(page_content=chunk.page_content + "\n补充内容。", metadata=metadata)
            )
        else:
            changed_docs.append(chunk)
    third = store.build(changed_docs)
    assert third["added"] > 0
    assert store.stats()["sources"] >= 1


def test_store_acl_filter(tmp_path: Path):
    settings = Settings()
    store = _build_store(tmp_path, settings)

    public = store.search("薪酬调整", k=10, filters={"acl": ["public"]})
    assert all(r.document.metadata["acl"] == "public" for r in public)
    assert not any("hr_policy.md" in r.document.metadata["source"] for r in public)

    hr = store.search("薪酬调整", k=10, filters={"acl": ["hr"]})
    assert any("hr_policy.md" in r.document.metadata["source"] for r in hr)


def test_rag_chain_refuses_without_evidence(tmp_path: Path):
    store = RAGStore(tmp_path, DeterministicFakeEmbeddings(), Settings())
    chain = RAGChain(Settings(), store=store, chat_model=build_fake_chat_model())
    result = chain.answer("一个完全不存在的问题")
    assert result.rejected is True
    assert "无法回答" in result.answer


def test_rag_chain_returns_sources(tmp_path: Path):
    settings = Settings()
    store = _build_store(tmp_path, settings)
    chain = RAGChain(
        settings,
        store=store,
        chat_model=build_fake_chat_model(["[来源: data/raw/demo/sop.md] 审核需 5 个工作日。"]),
    )
    result = chain.answer("报销审核需要多久")
    assert result.rejected is False
    assert result.sources
    assert result.answer.startswith("[来源:")
    assert "retrieval" in result.timings
