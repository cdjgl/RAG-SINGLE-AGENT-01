"""把 DuReader JSONL 样本转成可入库的 Markdown。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SETS = [
    ("trainset/search.train.json", "search_train_sample.md"),
    ("trainset/zhidao.train.json", "zhidao_train_sample.md"),
    ("devset/search.dev.json", "search_dev_sample.md"),
    ("devset/zhidao.dev.json", "zhidao_dev_sample.md"),
    ("testset/search.test.json", "search_test_sample.md"),
    ("testset/zhidao.test.json", "zhidao_test_sample.md"),
]


def convert(source: Path, output: Path, limit: int, name: str) -> int:
    records = []
    with source.open(encoding="utf-8") as handle:
        for line in handle:
            if len(records) >= limit:
                break
            line = line.strip()
            if line:
                records.append(json.loads(line))

    lines = [
        f"# DuReader 样本：{name}",
        "版本: v1.0",
        "生效日期: 2026-12-01",
        "可见范围: public",
        f"来源文件: {source.name}",
        f"样本数: {len(records)}",
        "",
        "本文件为 DuReader 2.0 数据集的前若干条样本，问题与答案来自原始标注，文档段落做了截断。",
        "",
    ]

    for index, item in enumerate(records, start=1):
        lines.append(f"## 问题 {index}")
        lines.append("")
        lines.append(f"问题：{item.get('question', '')}")
        lines.append(f"类型：{item.get('question_type', '')}")
        lines.append("")
        answers = item.get("answers") or []
        if answers:
            lines.append("参考答案：")
            for answer in answers[:3]:
                text = str(answer).replace("\n", " ").strip()
                lines.append(f"- {text}")
        else:
            lines.append("参考答案：无")
        lines.append("")

        documents = item.get("documents") or []
        selected = [doc for doc in documents if doc.get("is_selected")]
        docs = selected or documents[:2]
        if docs:
            lines.append("参考文档：")
            for doc in docs[:3]:
                title = str(doc.get("title", "")).replace("\n", " ").strip()
                paragraphs = doc.get("paragraphs") or []
                pos = doc.get("most_related_para")
                if isinstance(pos, int) and 0 <= pos < len(paragraphs):
                    body = str(paragraphs[pos])
                else:
                    body = " ".join(str(p) for p in paragraphs[:2])
                body = body.replace("\n", " ").strip()[:600]
                lines.append(f"- {title}：{body}")
            lines.append("")

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(records)


def main() -> None:
    parser = argparse.ArgumentParser(description="DuReader 样本转 Markdown")
    parser.add_argument("--source-dir", required=True, help="preprocessed 目录绝对路径")
    parser.add_argument("--output-dir", required=True, help="输出目录")
    parser.add_argument("--limit", type=int, default=100, help="每个数据集抽取条数")
    args = parser.parse_args()

    source_dir = Path(args.source_dir).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    for relative, filename in SETS:
        source = source_dir / relative
        if not source.is_file():
            print(f"跳过不存在的文件：{source}")
            continue
        count = convert(source, output_dir / filename, args.limit, source.stem)
        print(f"{source.name} -> {filename}，{count} 条")


if __name__ == "__main__":
    main()
