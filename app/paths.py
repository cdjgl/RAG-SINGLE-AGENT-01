"""项目路径解析：路径基于项目根，迁移时不需要改代码。"""

from __future__ import annotations

import os
from pathlib import Path


def _detect_project_root() -> Path:
    override = os.getenv("RAG_PROJECT_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = _detect_project_root()

CONFIG_DIR = PROJECT_ROOT / "config"
PROMPTS_DIR = PROJECT_ROOT / "prompts"
SKILLS_DIR = PROJECT_ROOT / "skills"
MCP_SERVERS_DIR = PROJECT_ROOT / "mcp_servers"
WEB_DIR = PROJECT_ROOT / "web"
DOCS_DIR = PROJECT_ROOT / "docs"

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
DEMO_DIR = RAW_DIR / "demo"
INDEX_DIR = DATA_DIR / "indices"
CHECKPOINT_DIR = DATA_DIR / "checkpoints"
LOG_DIR = DATA_DIR / "logs"


def resolve_path(value: str | Path) -> Path:
    """将字符串路径解析为绝对路径；相对路径一律相对项目根。"""
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def ensure_project_dirs() -> list[Path]:
    """创建运行所需目录，返回已创建的目录列表。"""
    dirs = [
        DATA_DIR,
        RAW_DIR,
        DEMO_DIR,
        INDEX_DIR,
        CHECKPOINT_DIR,
        LOG_DIR,
        CONFIG_DIR,
        PROMPTS_DIR,
        SKILLS_DIR,
        MCP_SERVERS_DIR,
        WEB_DIR,
    ]
    for directory in dirs:
        directory.mkdir(parents=True, exist_ok=True)
    return dirs
