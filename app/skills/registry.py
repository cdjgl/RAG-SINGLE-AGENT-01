"""扫描 skills 目录，把符合约定的插件注册为工具。"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml
from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field

from ..config import Settings, get_settings
from ..paths import SKILLS_DIR
from ..tools.registry import ToolRegistry

SKILL_PREFIX = "skill__"


class SkillSpec(BaseModel):
    name: str
    description: str
    version: str = "1.0.0"
    enabled: bool = True
    entrypoint: str = "implementation.py"
    function: str = ""


def load_skill_spec(path: Path) -> SkillSpec:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError("skill.yaml 顶层必须是映射")
    return SkillSpec(**data)


def _load_module(path: Path, module_name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载模块：{path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def register_skill_tools(
    registry: ToolRegistry,
    settings: Settings | None = None,
) -> list[dict[str, str]]:
    """扫描 Skill 目录并注册工具；单个 Skill 失败不影响其他 Skill。"""
    settings = settings or get_settings()
    results: list[dict[str, str]] = []
    if not settings.enable_skills or not SKILLS_DIR.is_dir():
        return results

    for directory in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
        config_path = directory / "skill.yaml"
        if not config_path.exists():
            results.append({"name": directory.name, "status": "error", "detail": "缺少 skill.yaml"})
            continue
        try:
            spec = load_skill_spec(config_path)
            if not spec.enabled:
                results.append({"name": directory.name, "status": "disabled", "detail": ""})
                continue

            entrypoint = directory / spec.entrypoint
            if not entrypoint.is_file():
                raise FileNotFoundError(f"入口文件不存在：{entrypoint}")

            module = _load_module(entrypoint, f"rag_skill_{directory.name}")
            function_name = spec.function or spec.name
            obj = getattr(module, function_name)
            if isinstance(obj, BaseTool):
                tool_obj = obj
            elif callable(obj):
                tool_obj = StructuredTool.from_function(
                    func=obj,
                    name=spec.name,
                    description=spec.description,
                )
            else:
                raise TypeError(f"{function_name} 不是工具或可调用对象")

            registered = registry.register(
                tool_obj,
                prefix=SKILL_PREFIX,
                source="skill",
            )
            results.append({"name": registered, "status": "ok", "detail": spec.version})
        except Exception as exc:  # noqa: BLE001
            results.append(
                {"name": directory.name, "status": "error", "detail": f"{type(exc).__name__}: {exc}"}
            )
    return results


def skill_report(results: list[dict[str, str]]) -> str:
    parts = []
    for item in results:
        if item["status"] == "ok":
            parts.append(f"  - {item['name']} 已加载（v{item['detail']}）")
        elif item["status"] == "disabled":
            parts.append(f"  - {item['name']} 已禁用")
        else:
            parts.append(f"  - {item['name']} 加载失败：{item['detail']}")
    return "\n".join(parts)
