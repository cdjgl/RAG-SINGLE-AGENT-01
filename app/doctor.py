"""环境自检：检查依赖、目录与配置。"""

from __future__ import annotations

import argparse
import importlib
import re
import sys
from importlib.metadata import PackageNotFoundError, version as dist_version

from . import PROJECT_NAME, __version__
from .config import api_key_configured, get_settings
from .paths import PROJECT_ROOT, ensure_project_dirs

REQUIRED_MODULES: list[tuple[str, str]] = [
    ("langchain", "langchain"),
    ("langchain-core", "langchain_core"),
    ("langchain-openai", "langchain_openai"),
    ("langchain-community", "langchain_community"),
    ("langchain-text-splitters", "langchain_text_splitters"),
    ("langgraph", "langgraph"),
    ("langgraph-checkpoint-sqlite", "langgraph.checkpoint.sqlite"),
    ("langchain-mcp-adapters", "langchain_mcp_adapters"),
    ("mcp", "mcp"),
    ("faiss-cpu", "faiss"),
    ("rank-bm25", "rank_bm25"),
    ("pydantic", "pydantic"),
    ("pydantic-settings", "pydantic_settings"),
    ("PyYAML", "yaml"),
    ("python-dotenv", "dotenv"),
    ("fastapi", "fastapi"),
    ("uvicorn", "uvicorn"),
    ("httpx", "httpx"),
    ("pypdf", "pypdf"),
    ("python-docx", "docx"),
]


def _version_tuple(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", text)
    return tuple(int(n) for n in nums[:3]) or (0,)


def _report(status: str, message: str) -> bool:
    print(f"[{status:4}] {message}")
    return status == "FAIL"


def check_python() -> bool:
    info = sys.version_info
    ok = info.major > 3 or (info.major == 3 and info.minor >= 11)
    return _report(
        "OK" if ok else "FAIL",
        f"Python {info.major}.{info.minor}.{info.micro}（要求 >=3.11）",
    )


def check_modules() -> bool:
    failed = False
    for dist, module in REQUIRED_MODULES:
        try:
            importlib.import_module(module)
            installed = ""
            try:
                installed = dist_version(dist)
            except PackageNotFoundError:
                installed = "未知版本"
            failed |= _report("OK", f"{dist} ({installed})")
        except Exception as exc:  # noqa: BLE001
            failed |= _report("FAIL", f"{dist} 无法导入：{type(exc).__name__}: {exc}")
    return failed


def check_version_constraints() -> bool:
    failed = False
    expected = {
        "langchain": (1, 5, 0),
        "langchain-core": (1, 8, 4),
        "langgraph": (1, 0, 0),
        "langchain-mcp-adapters": (0, 3, 2),
    }
    for dist, minimum in expected.items():
        try:
            current = _version_tuple(dist_version(dist))
            ok = current >= minimum
            failed |= _report(
                "OK" if ok else "FAIL",
                f"{dist} {dist_version(dist)} >= {'.'.join(map(str, minimum))}",
            )
        except PackageNotFoundError:
            failed |= _report("FAIL", f"{dist} 未安装")

    try:
        mcp_version = dist_version("mcp")
        ok = _version_tuple(mcp_version) < (2, 0, 0)
        failed |= _report(
            "OK" if ok else "FAIL",
            f"mcp {mcp_version} < 2.0.0（langchain-mcp-adapters 0.3.2 的硬约束）",
        )
    except PackageNotFoundError:
        failed |= _report("FAIL", "mcp 未安装")
    return failed


def check_dirs() -> bool:
    dirs = ensure_project_dirs()
    failed = False
    for directory in dirs:
        rel = directory.relative_to(PROJECT_ROOT)
        failed |= _report("OK", f"目录 {rel}/")
    return failed


def check_config() -> bool:
    import yaml

    failed = False
    settings = get_settings()
    for label, path in (("settings.yaml", PROJECT_ROOT / "config" / "settings.yaml"),
                        ("mcp_servers.yaml", settings.mcp_config_path)):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                raise ValueError("顶层必须是映射")
            failed |= _report("OK", f"{label} 可解析")
        except Exception as exc:  # noqa: BLE001
            failed |= _report("FAIL", f"{label} 解析失败：{exc}")

    if api_key_configured():
        failed |= _report("OK", "API Key 已配置（值已隐藏）")
    else:
        failed |= _report(
            "WARN",
            "API Key 未配置：离线测试可用，真实问答请先复制 .env.example 为 .env 并填写",
        )
    return failed


def check_location() -> bool:
    failed = False
    failed |= _report("OK", f"项目根：{PROJECT_ROOT}")
    mount = __import__("pathlib").Path("/mnt/workspace")
    if mount.exists() and not str(PROJECT_ROOT).startswith(str(mount)):
        failed |= _report(
            "WARN",
            "检测到魔搭环境但项目不在 /mnt/workspace 下，临时目录文件不会持久化",
        )
    return failed


def check_online() -> bool:
    if not api_key_configured():
        return _report("WARN", "未配置 API Key，跳过在线连通性检查")
    settings = get_settings()
    try:
        from langchain_openai import ChatOpenAI

        model = ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            temperature=0,
            max_tokens=8,
            max_retries=0,
            timeout=20,
        )
        model.invoke("ping")
        return _report("OK", "模型服务连通")
    except Exception as exc:  # noqa: BLE001
        return _report("FAIL", f"模型服务不可达：{type(exc).__name__}: {exc}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"{PROJECT_NAME} 环境自检")
    parser.add_argument("--online", action="store_true", help="同时检查模型服务连通性（消耗少量额度）")
    args = parser.parse_args(argv)

    print(f"=== {PROJECT_NAME} v{__version__} 环境自检 ===")
    failures = 0
    failures += check_python()
    failures += check_modules()
    failures += check_version_constraints()
    failures += check_dirs()
    failures += check_config()
    failures += check_location()
    if args.online:
        failures += check_online()

    if failures:
        print(f"\n结论：发现 {failures} 项问题，请按上方提示修复后重试。")
        return 1
    print("\n结论：全部通过（WARN 项不阻塞启动）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
