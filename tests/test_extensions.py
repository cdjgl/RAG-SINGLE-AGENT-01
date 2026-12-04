"""Skill 与 MCP 扩展层离线测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from app.config import Settings
from app.mcp.client import build_client_config, register_mcp_tools_sync
from app.skills.registry import register_skill_tools
from app.tools.registry import ToolRegistry


def test_skills_are_discovered():
    registry = ToolRegistry()
    results = register_skill_tools(registry, Settings())
    statuses = {item["status"] for item in results}
    assert statuses == {"ok"}
    names = [item["name"] for item in registry.list_tools()]
    assert "skill__hello" in names
    assert "skill__text_stats" in names
    assert all(item["source"] == "skill" for item in registry.list_tools())


def test_skill_tool_can_be_invoked():
    registry = ToolRegistry()
    register_skill_tools(registry, Settings())
    hello = registry.get("skill__hello")
    assert hello is not None
    result = hello.invoke({"name": "小明"})
    assert "小明" in str(result)


def test_skill_load_failure_is_isolated(tmp_path: Path, monkeypatch):
    import app.skills.registry as skill_registry

    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "skill.yaml").write_text(
        yaml.safe_dump({"name": "broken", "description": "坏插件", "function": "missing"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(skill_registry, "SKILLS_DIR", tmp_path)

    registry = ToolRegistry()
    results = register_skill_tools(registry, Settings())
    assert results[0]["status"] == "error"
    assert registry.get_tools() == []


def test_disabled_mcp_server_is_excluded(tmp_path: Path):
    config_path = tmp_path / "mcp.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {
                "servers": {
                    "off": {"enabled": False, "transport": "stdio", "command": "python", "args": []},
                    "on": {"enabled": True, "transport": "stdio", "command": "python", "args": ["x.py"]},
                }
            }
        ),
        encoding="utf-8",
    )
    settings = Settings(mcp_config=str(config_path))
    config = build_client_config(settings)
    assert "off" not in config
    assert "on" in config
    assert config["on"]["command"] == sys.executable


def test_mcp_tools_are_registered():
    registry = ToolRegistry()
    results = register_mcp_tools_sync(registry, Settings())
    assert any(item["status"] == "ok" for item in results), results
    names = [item["name"] for item in registry.list_tools()]
    assert "mcp__example__text_length" in names
    assert "mcp__example__echo" in names
    echo = registry.get("mcp__example__echo")
    assert echo is not None
    assert "hello" in str(echo.invoke({"text": "hello"}))
