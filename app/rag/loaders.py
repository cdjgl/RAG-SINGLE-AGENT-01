"""文档加载：Markdown / TXT / PDF / DOCX。"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..paths import PROJECT_ROOT, resolve_path

SUPPORTED_EXTENSIONS = {".md", ".markdown", ".txt", ".pdf", ".docx"}


@dataclass
class LoadedDoc:
    text: str
    metadata: dict = field(default_factory=dict)

    @property
    def source(self) -> str:
        return str(self.metadata.get("source", "unknown"))


def _relative_source(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _extract_front_metadata(text: str) -> dict:
    """从文档开头提取轻量元数据，不依赖 YAML front matter。"""
    head = "\n".join(text.splitlines()[:30])
    result: dict = {}

    title_match = re.search(r"^#\s+(.+)$", head, flags=re.MULTILINE)
    result["title"] = title_match.group(1).strip() if title_match else ""

    for key, pattern in (
        ("version", r"^(?:版本|version)\s*[:：]\s*(.+)$"),
        ("effective_date", r"^(?:生效日期|effective_date)\s*[:：]\s*(.+)$"),
        ("acl", r"^(?:可见范围|acl)\s*[:：]\s*(.+)$"),
    ):
        match = re.search(pattern, head, flags=re.MULTILINE | re.IGNORECASE)
        result[key] = match.group(1).strip() if match else ""

    return result


_ocr_engine = None


def _get_ocr():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr_engine = RapidOCR()
    return _ocr_engine


def _extract_pdf_text(path: Path) -> str:
    """先读文字层；扫描版无文字层时用本地 OCR 逐页识别。"""
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    try:
        pages = []
        for index, page in enumerate(reader.pages, start=1):
            pages.append((index, (page.extract_text() or "").strip()))
    finally:
        reader.close()
    if any(text for _, text in pages):
        return "\n\n".join(f"[第{index}页]\n{text}" for index, text in pages)

    import pypdfium2 as pdfium

    ocr = _get_ocr()
    pdf = pdfium.PdfDocument(str(path))
    try:
        total = len(pdf)
        limit = min(total, 20)
        scale = 1.5 if total <= 5 else 1.2
        parts = []
        for index in range(limit):
            image = pdf[index].render(scale=scale).to_pil()
            result, _ = ocr(image)
            lines = [item[1] for item in (result or [])]
            parts.append(f"[第{index + 1}页]\n" + "\n".join(lines))
        if total > limit:
            parts.append(f"[仅识别前 {limit} 页，共 {total} 页]")
        return "\n\n".join(parts)
    finally:
        pdf.close()


def load_document(path: Path) -> LoadedDoc:
    path = resolve_path(path)
    if not path.is_file():
        raise FileNotFoundError(f"文件不存在：{path}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"不支持的文件类型：{suffix}（支持：{sorted(SUPPORTED_EXTENSIONS)}）")

    if suffix in {".md", ".markdown", ".txt"}:
        text = path.read_text(encoding="utf-8", errors="replace")
    elif suffix == ".pdf":
        text = _extract_pdf_text(path)
    else:
        from docx import Document

        doc = Document(str(path))
        text = "\n".join(paragraph.text for paragraph in doc.paragraphs if paragraph.text.strip())
        for table in doc.tables:
            rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows]
            if rows:
                text += "\n\n[表格]\n" + "\n".join(rows)

    metadata = _extract_front_metadata(text)
    metadata.update(
        {
            "source": _relative_source(path),
            "format": suffix.lstrip("."),
            "version": metadata.get("version") or "v1",
            "effective_date": metadata.get("effective_date") or "",
            "acl": metadata.get("acl") or "public",
        }
    )
    metadata["source_hash"] = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    return LoadedDoc(text=text, metadata=metadata)


def load_document_bytes(filename: str, content: bytes, *, max_chars: int = 24000) -> LoadedDoc:
    """解析上传文件字节流，返回文本与元数据；不写入磁盘，不进入索引。"""
    from tempfile import NamedTemporaryFile

    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"不支持的文件类型：{suffix}（支持：{sorted(SUPPORTED_EXTENSIONS)}）")
    with NamedTemporaryFile(suffix=suffix, delete=False) as temp:
        temp.write(content)
        temp_path = Path(temp.name)
    try:
        doc = load_document(temp_path)
    finally:
        temp_path.unlink(missing_ok=True)
    text = doc.text[:max_chars]
    metadata = dict(doc.metadata)
    metadata.update({"source": filename, "uploaded": True, "truncated": len(doc.text) > max_chars})
    return LoadedDoc(text=text, metadata=metadata)


def load_directory(
    directory: str | Path,
    *,
    recursive: bool = True,
) -> tuple[list[LoadedDoc], list[dict]]:
    """加载目录下所有支持的文件；单个文件失败不影响其他文件。"""
    root = resolve_path(directory)
    if not root.is_dir():
        raise NotADirectoryError(f"目录不存在：{root}")

    pattern = "**/*" if recursive else "*"
    paths = sorted(p for p in root.glob(pattern) if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS)
    docs: list[LoadedDoc] = []
    failures: list[dict] = []

    for path in paths:
        try:
            docs.append(load_document(path))
        except Exception as exc:  # noqa: BLE001
            failures.append({"path": _relative_source(path), "error": f"{type(exc).__name__}: {exc}"})

    return docs, failures
