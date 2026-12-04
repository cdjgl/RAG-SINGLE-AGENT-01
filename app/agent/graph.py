"""LangGraph ReAct 图与 SQLite 会话。"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any, Iterator

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import MessagesState, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from ..config import Settings, get_settings
from ..paths import CHECKPOINT_DIR, PROMPTS_DIR

SOURCE_PATTERN = re.compile(r"\[来源[:：]\s*([^\]]+)\]")


def load_system_prompt() -> str:
    path = PROMPTS_DIR / "agent_system.txt"
    if not path.exists():
        raise FileNotFoundError(f"智能体提示词缺失：{path}")
    return path.read_text(encoding="utf-8")


def build_agent_graph(
    tools: list[BaseTool],
    model: BaseChatModel,
    *,
    checkpointer: Any,
    system_prompt: str | None = None,
) -> Any:
    prompt = system_prompt or load_system_prompt()

    def call_model(state: MessagesState) -> dict[str, Any]:
        messages = [SystemMessage(content=prompt)] + list(state["messages"])
        response = model.bind_tools(tools).invoke(messages)
        return {"messages": [response]}

    builder = StateGraph(MessagesState)
    builder.add_node("agent", call_model)
    builder.add_node("tools", ToolNode(tools))
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=checkpointer)


class AgentSession:
    """会话封装：同一 session_id 保留多轮上下文。"""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        tools: list[BaseTool] | None = None,
        chat_model: BaseChatModel | None = None,
        checkpointer: Any | None = None,
        db_path: Path | None = None,
        system_prompt: str | None = None,
    ) -> None:
        os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
        self.settings = settings or get_settings()
        self.tools = tools or []
        self._owns_checkpointer = checkpointer is None
        self._checkpointer_cm = None
        if checkpointer is None:
            # 3.x 的 from_conn_string 是上下文管理器；手动进入以维持长会话连接。
            self._checkpointer_cm = SqliteSaver.from_conn_string(
                str(db_path or CHECKPOINT_DIR / "agent.sqlite3")
            )
            self.checkpointer = self._checkpointer_cm.__enter__()
        else:
            self.checkpointer = checkpointer
        self.graph = build_agent_graph(
            self.tools,
            chat_model,
            checkpointer=self.checkpointer,
            system_prompt=system_prompt,
        )

    def _config(self, session_id: str) -> dict[str, Any]:
        return {
            "configurable": {"thread_id": session_id},
            "recursion_limit": self.settings.agent_recursion_limit,
        }

    @staticmethod
    def _final_text(messages: list[Any]) -> str:
        for message in reversed(messages):
            if isinstance(message, AIMessage) and not message.tool_calls and message.content:
                return str(message.content)
        return ""

    def ask(self, query: str, session_id: str | None = None) -> str:
        session_id = session_id or self.settings.session_id
        result = self.graph.invoke(
            {"messages": [HumanMessage(content=query)]},
            config=self._config(session_id),
        )
        return self._final_text(result.get("messages", []))

    def ask_with_sources(
        self,
        query: str,
        session_id: str | None = None,
        context: str | None = None,
    ) -> tuple[str, list[str]]:
        """兼容旧调用：返回结果与来源，忽略观测数据。"""
        answer, sources, _ = self.ask_with_trace(query, session_id=session_id, context=context)
        return answer, sources

    def ask_with_trace(
        self,
        query: str,
        session_id: str | None = None,
        context: str | None = None,
    ) -> tuple[str, list[str], dict[str, Any]]:
        """返回结果、来源与结构化观测数据（工具链、召回分数、耗时）。"""
        session_id = session_id or self.settings.session_id
        config = self._config(session_id)
        started = time.perf_counter()
        try:
            state = self.graph.get_state({"configurable": {"thread_id": session_id}})
            before = len((state.values or {}).get("messages", []))
        except Exception:  # noqa: BLE001
            before = 0
        user_text = query
        if context and context.strip():
            user_text = (
                "以下是用户本次上传的文档内容，仅用于回答当前问题，不作为知识库资料：\n"
                f"---\n{context.strip()}\n---\n\n"
                f"问题：{query}"
            )
        result = self.graph.invoke(
            {"messages": [HumanMessage(content=user_text)]},
            config=config,
        )
        elapsed = time.perf_counter() - started
        messages = result.get("messages", [])
        answer = self._final_text(messages)
        sources: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        retrieval: list[dict[str, Any]] = []
        for message in messages[before:]:
            if isinstance(message, ToolMessage):
                tool_calls.append({"name": message.name, "chars": len(str(message.content))})
                if message.name == "rag_search":
                    sources.extend(SOURCE_PATTERN.findall(str(message.content)))
                    for match in re.finditer(r"（版本\s*([^，\n]+)，相似度\s*([\d.]+)）", str(message.content)):
                        retrieval.append({"version": match.group(1).strip(), "score": float(match.group(2))})
            elif isinstance(message, AIMessage) and message.tool_calls:
                for call in message.tool_calls:
                    tool_calls.append({"name": call.get("name", ""), "args": call.get("args", {})})
        if any(word in answer for word in ("无法回答", "无法提供", "未包含相关")):
            sources = []
        trace = {
            "tool_calls": tool_calls,
            "retrieval": retrieval,
            "timings": {"total": round(elapsed, 3)},
        }
        return answer, sorted(set(sources)), trace

    def ask_stream(self, query: str, session_id: str | None = None) -> Iterator[str]:
        session_id = session_id or self.settings.session_id
        stream = self.graph.stream(
            {"messages": [HumanMessage(content=query)]},
            config=self._config(session_id),
            stream_mode="messages",
        )
        for event in stream:
            chunk = event[0] if isinstance(event, tuple) else event
            if isinstance(chunk, AIMessageChunk) and chunk.content and not chunk.tool_calls:
                yield str(chunk.content)

    def close(self) -> None:
        if not self._owns_checkpointer:
            return
        if self._checkpointer_cm is not None:
            self._checkpointer_cm.__exit__(None, None, None)
        elif hasattr(self.checkpointer, "close"):
            self.checkpointer.close()
