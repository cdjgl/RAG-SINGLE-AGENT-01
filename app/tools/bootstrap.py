"""汇总内置、Skill 与 MCP 工具。"""

from __future__ import annotations

from ..config import Settings, get_settings
from ..mcp.client import register_mcp_tools_sync
from ..rag.chain import RAGChain
from ..skills.registry import register_skill_tools
from .builtin import build_rag_search_tool, calculator, current_time
from .registry import ToolRegistry


def build_tool_registry(
    settings: Settings | None = None,
    *,
    rag_chain: RAGChain | None = None,
    include_mcp: bool = True,
) -> ToolRegistry:
    settings = settings or get_settings()
    registry = ToolRegistry(max_output_chars=settings.max_tool_output_chars)

    registry.register(calculator, source="builtin")
    registry.register(current_time, source="builtin")
    if rag_chain is not None:
        registry.register(build_rag_search_tool(rag_chain), source="builtin")

    register_skill_tools(registry, settings)
    if include_mcp and settings.enable_mcp:
        register_mcp_tools_sync(registry, settings)

    return registry
