"""文档切分。"""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from .loaders import LoadedDoc


def build_splitter(chunk_size: int, chunk_overlap: int) -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "；", "，", " ", ""],
        keep_separator=True,
        add_start_index=True,
    )


def split_documents(
    docs: list[LoadedDoc],
    *,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[Document]:
    splitter = build_splitter(chunk_size, chunk_overlap)
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
        strip_headers=False,
    )

    results: list[Document] = []
    for doc in docs:
        base_metadata = dict(doc.metadata)
        if base_metadata.get("format") in {"md", "markdown"}:
            sections = markdown_splitter.split_text(doc.text) or [
                Document(page_content=doc.text, metadata={})
            ]
        else:
            sections = [Document(page_content=doc.text, metadata={})]

        for section in sections:
            for piece in splitter.split_text(section.page_content):
                if not piece.strip():
                    continue
                metadata = dict(base_metadata)
                metadata.update(section.metadata)
                metadata["chunk_index"] = len(results)
                results.append(Document(page_content=piece, metadata=metadata))
    return results
