"""检索层离线评估：不调用大模型，只量化召回质量。"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def hit_at_k(sources: list[str], expected: list[str], k: int) -> bool:
    """前 k 条结果中是否命中任一预期来源。"""
    return any(
        any(name in str(source) for name in expected)
        for source in sources[:k]
    )


def reciprocal_rank(sources: list[str], expected: list[str]) -> float:
    for index, source in enumerate(sources, start=1):
        if any(name in str(source) for name in expected):
            return 1.0 / index
    return 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="RAG 检索层离线评估")
    parser.add_argument("--golden", default=str(ROOT / "evals" / "golden_questions.json"))
    parser.add_argument("--report", default=str(ROOT / "evals" / "retrieval_report.json"))
    parser.add_argument("--k", type=int, default=6, help="召回条数，默认与 retrieval_k 一致")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    import sys
    sys.path.insert(0, str(ROOT))
    from app.config import get_settings
    from app.rag.embeddings import build_embeddings
    from app.rag.vectorstore import RAGStore

    cases = json.loads(Path(args.golden).read_text(encoding="utf-8"))
    if args.limit:
        cases = cases[: args.limit]
    settings = get_settings()
    store = RAGStore(ROOT / "data" / "indices", build_embeddings(settings), settings)

    results = []
    for case in cases:
        if case.get("expect_refusal") or not case.get("expected_source"):
            continue
        expected = [s.strip() for s in str(case["expected_source"]).split("|") if s.strip()]
        started = time.perf_counter()
        hits = store.search(case["question"], k=args.k)
        sources = [str(hit.document.metadata.get("source", "")) for hit in hits]
        results.append({
            "id": case["id"],
            "question": case["question"],
            "expected": expected,
            "retrieved": sources,
            "scores": [round(hit.final_score, 4) for hit in hits],
            "hit1": hit_at_k(sources, expected, 1),
            "hit3": hit_at_k(sources, expected, 3),
            "hit5": hit_at_k(sources, expected, 5),
            "rr": reciprocal_rank(sources, expected),
            "latency": round(time.perf_counter() - started, 4),
        })

    total = len(results)
    report = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "k": args.k,
        "total": total,
        "metrics": {
            "hit@1": round(sum(r["hit1"] for r in results) / total, 4) if total else 0,
            "hit@3": round(sum(r["hit3"] for r in results) / total, 4) if total else 0,
            "hit@5": round(sum(r["hit5"] for r in results) / total, 4) if total else 0,
            "mrr": round(sum(r["rr"] for r in results) / total, 4) if total else 0,
            "avg_latency_s": round(sum(r["latency"] for r in results) / total, 4) if total else 0,
        },
        "cases": results,
    }
    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    metrics = report["metrics"]
    print(f"cases={total} hit@1={metrics['hit@1']} hit@3={metrics['hit@3']} "
          f"hit@5={metrics['hit@5']} mrr={metrics['mrr']} avg={metrics['avg_latency_s']}s")
    for item in results:
        flag = "HIT" if item["hit1"] else "   "
        print(f"[{flag}] #{item['id']} {item['question'][:40]}")


if __name__ == "__main__":
    main()
