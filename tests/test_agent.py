"""工具层与智能体离线测试。"""

from __future__ import annotations

from pathlib import Path

from langchain_core.tools import tool

from app.agent.graph import AgentSession
from app.config import Settings
from app.llm import build_fake_chat_model
from app.rag.chain import RAGChain
from app.rag.embeddings import DeterministicFakeEmbeddings
from app.rag.vectorstore import RAGStore
from app.tools.bootstrap import build_tool_registry
from app.tools.builtin import calculator, current_time
from app.tools.registry import ToolRegistry


def test_registry_registers_and_disables():
    registry = ToolRegistry()
    registry.register(calculator, source="builtin")
    registry.register(current_time, source="builtin")
    assert len(registry.get_tools()) == 2
    registry.disable("calculator")
    assert [t.name for t in registry.get_tools()] == ["current_time"]
    registry.enable("calculator")
    assert len(registry.get_tools()) == 2


def test_registry_detects_name_collision():
    registry = ToolRegistry()

    @tool
    def calculator(a: int, b: int) -> int:
        """测试用同名工具。"""
        return a + b

    registry.register(calculator)
    try:
        registry.register(calculator)
    except ValueError as exc:
        assert "冲突" in str(exc)
    else:
        raise AssertionError("应当检测出工具名称冲突")


def test_registry_wraps_tool_errors():
    registry = ToolRegistry()
    registry.register(calculator)
    tool_obj = registry.get("calculator")
    assert tool_obj is not None
    assert callable(tool_obj.handle_tool_error)
    message = tool_obj.handle_tool_error(ValueError("bad expression"))
    assert "执行失败" in message and "bad expression" in message


def test_calculator_safe_eval():
    assert calculator.invoke({"expression": "(12+8)*3"}) == "60"
    try:
        calculator.invoke({"expression": "__import__('os').system('echo hi')"})
    except Exception as exc:
        assert "失败" in str(exc) or "Error" in str(exc) or "仅支持" in str(exc)
    else:
        raise AssertionError("不安全表达式不应被执行")


def test_build_tool_registry_with_rag(tmp_path: Path):
    settings = Settings()
    store = RAGStore(tmp_path, DeterministicFakeEmbeddings(), settings)
    chain = RAGChain(settings, store=store, chat_model=build_fake_chat_model())
    registry = build_tool_registry(settings, rag_chain=chain)
    names = [item["name"] for item in registry.list_tools()]
    assert "rag_search" in names
    assert "calculator" in names


def test_agent_session_multi_turn(tmp_path: Path):
    settings = Settings()
    registry = build_tool_registry(settings)
    session = AgentSession(
        settings,
        tools=registry.get_tools(),
        chat_model=build_fake_chat_model(["第一轮回答", "第二轮回答"]),
        db_path=tmp_path / "session.sqlite3",
    )
    try:
        assert session.ask("你好", session_id="t1") == "第一轮回答"
        assert session.ask("继续", session_id="t1") == "第二轮回答"
        state = session.graph.get_state({"configurable": {"thread_id": "t1"}})
        assert len(state.values["messages"]) >= 4
    finally:
        session.close()


def test_agent_stream(tmp_path: Path):
    settings = Settings()
    session = AgentSession(
        settings,
        tools=build_tool_registry(settings).get_tools(),
        chat_model=build_fake_chat_model(["流式答案"]),
        db_path=tmp_path / "stream.sqlite3",
    )
    try:
        chunks = list(session.ask_stream("说点什么", session_id="s1"))
        assert "".join(chunks) == "流式答案"
        assert len(chunks) > 1
    finally:
        session.close()
