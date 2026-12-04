"""用 golden dataset 跑一轮问答评估。"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def check_case(case: dict, data: dict) -> bool:
    answer = str(data.get("answer", ""))
    sources = data.get("sources") or []
    compact = answer.replace(" ", "")

    if case.get("expect_refusal"):
        return any(
            word in answer
            for word in ["无法回答", "无法提供", "无法明确回答", "未包含相关", "没有相关规定"]
        )

    expected = case.get("expected_source")
    if expected:
        accepted = [item.strip() for item in str(expected).split("|") if item.strip()]
        has_source = any(
            any(name in str(source) for name in accepted) for source in sources
        )
        if not has_source and not any(name in answer for name in accepted):
            return False

    keywords = case.get("keywords") or []
    return not keywords or any(str(keyword).replace(" ", "") in compact for keyword in keywords)


def main() -> None:
    parser = argparse.ArgumentParser(description="RAG 问答效果评估")
    parser.add_argument("--golden", default=str(ROOT / "evals" / "golden_questions.json"))
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 条，0 表示全部")
    parser.add_argument("--report", default=str(ROOT / "evals" / "last_report.json"))
    args = parser.parse_args()

    cases = json.loads(Path(args.golden).read_text(encoding="utf-8"))
    if args.limit:
        cases = cases[: args.limit]

    results = []
    with httpx.Client(base_url=args.base_url, timeout=120) as client:
        for case in cases:
            item = {
                "id": case["id"],
                "question": case["question"],
                "type": case.get("type"),
                "expected_source": case.get("expected_source"),
            }
            try:
                response = client.post(
                    "/chat",
                    json={
                        "message": case["question"],
                        "session_id": f"eval-{case['id']}",
                    },
                )
                data = response.json()
                item["passed"] = response.status_code == 200 and check_case(case, data)
                item["sources"] = data.get("sources", [])
                item["trace"] = data.get("trace") or {}
                item["timings"] = data.get("timings") or {}
                item["answer"] = data.get("answer", "")[:400]
                if response.status_code != 200:
                    item["error"] = data.get("detail", "")
            except Exception as exc:  # noqa: BLE001
                item["passed"] = False
                item["error"] = f"{type(exc).__name__}: {exc}"
            results.append(item)

    passed = sum(1 for item in results if item["passed"])
    answerable = [c for c in cases if not c.get("expect_refusal")]
    hit = 0
    for case, item in zip(cases, results):
        if case.get("expect_refusal") or not case.get("expected_source"):
            continue
        accepted = [s.strip() for s in str(case["expected_source"]).split("|") if s.strip()]
        if any(
            any(name in str(source) for name in accepted)
            for source in item.get("sources", [])
        ):
            hit += 1
    latencies = sorted(
        float(item.get("timings", {}).get("total", 0))
        for item in results if item.get("timings")
    )
    p95_index = max(0, int(len(latencies) * 0.95) - 1)
    tool_used = sum(
        1 for item in results
        if any(call.get("name") for call in item.get("trace", {}).get("tool_calls", []))
    )
    metrics = {
        "answer_accuracy": round(passed / len(results), 4) if results else 0,
        "source_hit_rate": round(hit / len(answerable), 4) if answerable else 0,
        "tool_usage_rate": round(tool_used / len(results), 4) if results else 0,
        "avg_latency_s": round(sum(latencies) / len(latencies), 3) if latencies else 0,
        "p95_latency_s": round(latencies[p95_index], 3) if latencies else 0,
    }
    report = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "base_url": args.base_url,
        "total": len(results),
        "passed": passed,
        "accuracy": round(passed / len(results), 4) if results else 0,
        "metrics": metrics,
        "cases": results,
    }
    Path(args.report).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"passed {passed}/{len(results)} accuracy={report['accuracy']}")
    print(
        "metrics: source_hit={source_hit_rate} tool_usage={tool_usage_rate} "
        "avg={avg_latency_s}s p95={p95_latency_s}s".format(**metrics)
    )
    for item in results:
        flag = "PASS" if item["passed"] else "FAIL"
        print(f"[{flag}] #{item['id']} {item['question']}")


if __name__ == "__main__":
    main()
