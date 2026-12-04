"""文档入库命令。"""

from __future__ import annotations

import argparse
import json

from ..config import get_settings
from ..paths import INDEX_DIR, PROJECT_ROOT, RAW_DIR
from .embeddings import build_embeddings
from .loaders import load_directory
from .splitters import split_documents
from .vectorstore import RAGStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="构建或增量更新 RAG 索引")
    parser.add_argument("--source-dir", default=str(RAW_DIR), help="文档目录，默认 data/raw（含 demo 与 business）")
    parser.add_argument("--rebuild", action="store_true", help="全量重建索引")
    parser.add_argument("--fake", action="store_true", help="使用确定性假向量，离线验证流程")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    args = parser.parse_args(argv)

    settings = get_settings()
    if not args.fake and not settings.openai_api_key.strip():
        parser.error("未配置 OPENAI_API_KEY；如需离线验证流程请加 --fake")

    docs, failures = load_directory(args.source_dir)
    if not docs:
        print("没有找到可入库文档（支持 .md/.markdown/.txt/.pdf/.docx）")
        return 1

    chunks = split_documents(
        docs,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    store = RAGStore(INDEX_DIR, build_embeddings(settings, fake=args.fake), settings)
    summary = store.build(chunks, rebuild=args.rebuild)
    summary.update(
        {
            "documents": len(docs),
            "failed_files": failures,
            "index_dir": str(INDEX_DIR.relative_to(PROJECT_ROOT)),
        }
    )

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"文档数：{summary['documents']}，新增块：{summary['added']}，总块数：{summary['total_chunks']}")
        print(f"更新文档：{summary['updated']}，移除文档：{summary['removed']}")
        if failures:
            print(f"失败文件 {len(failures)} 个：")
            for item in failures:
                print(f"  - {item['path']}: {item['error']}")
        print(f"索引目录：{summary['index_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
