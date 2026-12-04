"""交互式命令行问答入口。"""

from __future__ import annotations

import argparse
import uuid

from . import PROJECT_NAME, __version__
from .agent.graph import AgentSession
from .config import get_settings
from .llm import build_chat_model, build_fake_chat_model
from .rag.chain import RAGChain
from .tools.bootstrap import build_tool_registry

HELP = """可用命令：
  /help      显示本帮助
  /tools     查看已注册工具
  /skills    查看 Skill 工具（阶段 4 后可用）
  /mcp       查看 MCP 工具（阶段 4 后可用）
  /new       开启新会话
  /session   显示当前会话 ID
  /quit      退出
"""


def _create_rag_chain(settings):
    try:
        return RAGChain(settings)
    except RuntimeError as exc:
        print(f"[提示] RAG 检索不可用：{exc}")
        return None


def _create_chat_model(settings):
    try:
        return build_chat_model(settings)
    except RuntimeError as exc:
        print(f"[提示] {exc}")
        print("[提示] 当前为离线演示模式：回答为固定文本，工具调用不会真正执行。")
        return build_fake_chat_model(
            ["[来源: data/raw/demo/sop.md] 离线演示模式：请先配置 .env 中的 API Key。"]
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"{PROJECT_NAME} 命令行问答")
    parser.add_argument("--session", default=None, help="会话 ID；相同 ID 可续接历史对话")
    args = parser.parse_args(argv)

    settings = get_settings()
    session_id = args.session or settings.session_id
    print(f"{PROJECT_NAME} v{__version__} — 输入 /help 查看命令")

    rag_chain = _create_rag_chain(settings)
    registry = build_tool_registry(settings, rag_chain=rag_chain)
    model = _create_chat_model(settings)
    session = AgentSession(settings, tools=registry.get_tools(), chat_model=model)

    print(f"会话：{session_id}；已注册工具：{len(registry.get_tools())} 个")
    try:
        while True:
            try:
                raw_input = input("\n你> ")
                if "\ufeff" in raw_input:
                    raw_input = raw_input.replace("\ufeff", "").strip("'\"")
                user_input = raw_input.strip()
            except (EOFError, KeyboardInterrupt):
                print("\n再见。")
                break
            if not user_input:
                continue
            if user_input == "/quit":
                print("再见。")
                break
            if user_input == "/help":
                print(HELP)
                continue
            if user_input == "/tools":
                for item in registry.list_tools():
                    flag = "启用" if item["enabled"] else "禁用"
                    print(f"  - {item['name']} [{item['source']}, {flag}] {item['description'][:80]}")
                continue
            if user_input in {"/skills", "/mcp"}:
                source = "skill" if user_input == "/skills" else "mcp"
                items = registry.by_source(source)
                if not items:
                    print(f"  （未发现已启用的 {source} 工具）")
                for item in items:
                    flag = "启用" if item["enabled"] else "禁用"
                    print(f"  - {item['name']} [{flag}] {item['description'][:80]}")
                continue
            if user_input == "/new":
                session_id = uuid.uuid4().hex[:8]
                print(f"已切换到新会话：{session_id}")
                continue
            if user_input == "/session":
                print(f"当前会话：{session_id}")
                continue

            print("助手> ", end="", flush=True)
            try:
                for token in session.ask_stream(user_input, session_id=session_id):
                    print(token, end="", flush=True)
                print()
            except Exception as exc:  # noqa: BLE001
                print(f"\n[错误] {type(exc).__name__}: {exc}")
                print("[提示] 可查看 docs/TROUBLESHOOTING.md 或运行 python -m app.doctor。")
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
