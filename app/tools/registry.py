"""工具注册表。"""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from langchain_core.tools import BaseTool


def _async_to_sync(coroutine: Callable[..., Any]) -> Callable[..., Any]:
    def sync_call(*args: Any, **kwargs: Any) -> Any:
        return asyncio.run(coroutine(*args, **kwargs))

    return sync_call


class ToolRegistry:
    def __init__(self, max_output_chars: int = 4000) -> None:
        self._tools: dict[str, BaseTool] = {}
        self._sources: dict[str, str] = {}
        self._disabled: set[str] = set()
        self.max_output_chars = max_output_chars

    def register(
        self,
        tool: BaseTool,
        *,
        prefix: str = "",
        source: str = "builtin",
        enabled: bool = True,
    ) -> str:
        name = f"{prefix}{tool.name}" if prefix else tool.name
        if name in self._tools:
            raise ValueError(f"工具名称冲突：{name}（来源：{self._sources.get(name)} 与 {source}）")

        tool.name = name
        tool.description = f"[{source}] {tool.description}"
        tool.handle_tool_error = (
            lambda exc, tool_name=name: f"[{tool_name}] 工具执行失败：{type(exc).__name__}: {exc}"
        )

        original = tool.func
        if original is None and getattr(tool, "coroutine", None) is not None:
            original = _async_to_sync(tool.coroutine)
            tool.func = original

        if original is not None:
            response_format = tool.response_format

            def _truncate(text: str) -> str:
                limit = self.max_output_chars
                return text if len(text) <= limit else text[:limit] + f"\n…（已截断，共 {len(text)} 字符）"

            def wrapped(*args: Any, **kwargs: Any) -> Any:
                result = original(*args, **kwargs)
                if response_format == "content_and_artifact" and isinstance(result, tuple):
                    content, artifact = result
                    return (_truncate(str(content)), artifact)
                return _truncate(str(result))

            tool.func = wrapped

        self._tools[name] = tool
        self._sources[name] = source
        if not enabled:
            self._disabled.add(name)
        return name

    def disable(self, name: str) -> None:
        self._disabled.add(name)

    def enable(self, name: str) -> None:
        self._disabled.discard(name)

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def get_tools(self) -> list[BaseTool]:
        return [tool for name, tool in self._tools.items() if name not in self._disabled]

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": name,
                "source": self._sources.get(name, "unknown"),
                "description": tool.description,
                "enabled": name not in self._disabled,
            }
            for name, tool in self._tools.items()
        ]

    def by_source(self, source: str) -> list[dict[str, Any]]:
        return [item for item in self.list_tools() if item["source"] == source]
