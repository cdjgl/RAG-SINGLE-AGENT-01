"""MCP 客户端：把 Server 上的工具转成 LangChain 工具。"""

from __future__ import annotations

import asyncio
import sys
from typing import Any

import yaml
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from ..config import Settings, get_settings
from ..paths import PROJECT_ROOT, resolve_path
from ..tools.registry import ToolRegistry

MCP_PREFIX = "mcp__"


def load_mcp_servers_config(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    path = settings.mcp_config_path
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get("servers", {}) if isinstance(data, dict) else {}


def build_client_config(settings: Settings | None = None) -> dict[str, Any]:
    """把项目 YAML 转成 MultiServerMCPClient 所需配置，解析占位符与解释器路径。"""
    settings = settings or get_settings()
    raw = load_mcp_servers_config(settings)
    result: dict[str, Any] = {}

    for name, item in raw.items():
        if not isinstance(item, dict) or not item.get("enabled", True):
            continue
        transport = item.get("transport", "stdio")
        if transport == "stdio":
            command = item.get("command", "python")
            if command in {"python", "python3"}:
                command = sys.executable
            args = [
                str(resolve_path(str(arg).replace("${PROJECT_ROOT}", str(PROJECT_ROOT))))
                for arg in item.get("args", [])
            ]
            result[name] = {"transport": "stdio", "command": command, "args": args}
        elif transport in {"http", "sse"}:
            config: dict[str, Any] = {"transport": transport, "url": item.get("url", "")}
            if item.get("headers"):
                config["headers"] = item["headers"]
            result[name] = config
        else:
            raise ValueError(f"不支持的 MCP transport：{transport}（server={name}）")
    return result


async def load_tools_by_server(config: dict[str, Any]) -> dict[str, list[BaseTool]]:
    """按 server 分组加载工具。"""
    if not config:
        return {}
    grouped: dict[str, list[BaseTool]] = {}
    for name, server_config in config.items():
        client = MultiServerMCPClient({name: server_config})
        # get_tools() 每次调用新建会话，避免持有已关闭的连接。
        grouped[name] = await client.get_tools()
    return grouped


async def register_mcp_tools_async(
    registry: ToolRegistry,
    settings: Settings | None = None,
) -> list[dict[str, str]]:
    settings = settings or get_settings()
    results: list[dict[str, str]] = []
    if not settings.enable_mcp:
        return results

    try:
        config = build_client_config(settings)
    except Exception as exc:  # noqa: BLE001
        return [{"name": "config", "status": "error", "detail": f"{type(exc).__name__}: {exc}"}]

    for name in config:
        try:
            grouped = await load_tools_by_server({name: config[name]})
            for tool_obj in grouped.get(name, []):
                registered = registry.register(
                    tool_obj,
                    prefix=f"{MCP_PREFIX}{name}__",
                    source="mcp",
                )
                results.append({"name": registered, "status": "ok", "detail": name})
        except Exception as exc:  # noqa: BLE001
            results.append(
                {"name": name, "status": "error", "detail": f"{type(exc).__name__}: {exc}"}
            )
    return results


def register_mcp_tools_sync(
    registry: ToolRegistry,
    settings: Settings | None = None,
) -> list[dict[str, str]]:
    """CLI 等同步入口使用；FastAPI 启动阶段请使用 async 版本。"""
    try:
        return asyncio.run(register_mcp_tools_async(registry, settings))
    except RuntimeError as exc:
        return [{"name": "event-loop", "status": "error", "detail": str(exc)}]


def mcp_report(results: list[dict[str, str]]) -> str:
    parts = []
    for item in results:
        if item["status"] == "ok":
            parts.append(f"  - {item['name']} 已加载（server={item['detail']}）")
        else:
            parts.append(f"  - {item['name']} 失败：{item['detail']}")
    return "\n".join(parts)
