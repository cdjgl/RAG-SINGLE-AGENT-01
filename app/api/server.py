"""HTTP API 与静态页面。"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import PROJECT_NAME, __version__
from ..agent.graph import AgentSession
from ..config import get_settings
from ..llm import build_chat_model, build_fake_chat_model
from ..logging_setup import configure_logging
from ..mcp.client import register_mcp_tools_async
from ..paths import RAW_DIR, WEB_DIR, resolve_path
from ..rag.chain import RAGChain
from ..rag.loaders import load_document_bytes
from ..tools.bootstrap import build_tool_registry

_state: dict[str, Any] = {}
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings)

    rag_chain: RAGChain | None = None
    try:
        rag_chain = RAGChain(settings)
    except RuntimeError as exc:
        _state["rag_error"] = str(exc)

    registry = build_tool_registry(settings, rag_chain=rag_chain, include_mcp=False)
    if settings.enable_mcp:
        _state["mcp_report"] = await register_mcp_tools_async(registry, settings)

    try:
        model = build_chat_model(settings)
    except RuntimeError:
        model = build_fake_chat_model(["[来源: data/raw/demo/sop.md] 离线演示模式：请先配置 API Key。"])
        _state["offline"] = True

    session = AgentSession(settings, tools=registry.get_tools(), chat_model=model)
    _state["registry"] = registry
    _state["session"] = session
    _state["settings"] = settings
    yield
    session.close()
    _state.clear()


app = FastAPI(title=PROJECT_NAME, version=__version__, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None
    filters: dict[str, Any] | None = None
    context: str | None = None


class UploadResponse(BaseModel):
    filename: str
    text: str
    chars: int
    truncated: bool = False


class ChatResponse(BaseModel):
    answer: str
    sources: list[str]
    session_id: str
    timings: dict[str, float] = Field(default_factory=dict)
    trace: dict[str, Any] | None = None
    offline: bool = False


class RegenerateRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1)
    keep: int = Field(ge=0)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"{type(exc).__name__}: {exc}"},
    )


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    registry = _state.get("registry")
    return {
        "status": "ok",
        "version": __version__,
        "tools": len(registry.get_tools()) if registry else 0,
        "offline": bool(_state.get("offline")),
        "rag_error": _state.get("rag_error"),
    }


@app.get("/tools")
async def list_tools() -> list[dict[str, Any]]:
    registry = _state.get("registry")
    return registry.list_tools() if registry else []


@app.get("/skills")
async def list_skills() -> list[dict[str, Any]]:
    registry = _state.get("registry")
    return registry.by_source("skill") if registry else []


@app.get("/mcp/servers")
async def list_mcp_servers() -> list[dict[str, Any]]:
    registry = _state.get("registry")
    return registry.by_source("mcp") if registry else []


@app.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)) -> UploadResponse:
    """解析上传文档为文本，仅返回给前端作为本轮临时上下文，不落盘、不入库。"""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="文件不能超过 20MB")
    try:
        doc = await asyncio.to_thread(load_document_bytes, file.filename or "upload.txt", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"解析失败：{type(exc).__name__}: {exc}") from exc
    return UploadResponse(
        filename=file.filename or "upload.txt",
        text=doc.text,
        chars=len(doc.text),
        truncated=bool(doc.metadata.get("truncated")),
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    session: AgentSession | None = _state.get("session")
    if session is None:
        raise HTTPException(status_code=503, detail="服务尚未就绪")

    settings = _state["settings"]
    session_id = payload.session_id or settings.session_id
    started = time.perf_counter()
    try:
        answer, sources, trace = await asyncio.to_thread(
            session.ask_with_trace,
            payload.message,
            session_id=session_id,
            context=payload.context,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc
    total = round(time.perf_counter() - started, 3)
    logger.info("rag_trace %s", json.dumps({
        "session_id": session_id,
        "question": payload.message[:100],
        "sources": sources,
        "tool_calls": trace.get("tool_calls", []),
        "retrieval": trace.get("retrieval", []),
        "total": total,
    }, ensure_ascii=False))
    return ChatResponse(
        answer=answer,
        sources=sources,
        session_id=session_id,
        timings={"total": total},
        trace=trace,
        offline=bool(_state.get("offline")),
    )


@app.post("/chat/regenerate", response_model=ChatResponse)
async def regenerate(payload: RegenerateRequest) -> ChatResponse:
    session: AgentSession | None = _state.get("session")
    if session is None:
        raise HTTPException(status_code=503, detail="服务尚未就绪")

    config = {"configurable": {"thread_id": payload.session_id}}
    started = time.perf_counter()
    try:
        state = await asyncio.to_thread(session.graph.get_state, config)
        kept = list(state.values.get("messages", []))[: payload.keep]
        await asyncio.to_thread(session.graph.update_state, config, {"messages": kept})
        answer, sources = await asyncio.to_thread(
            session.ask_with_sources, payload.message, session_id=payload.session_id
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc
    return ChatResponse(
        answer=answer,
        sources=sources,
        session_id=payload.session_id,
        timings={"total": round(time.perf_counter() - started, 3)},
        offline=bool(_state.get("offline")),
    )


@app.get("/source", include_in_schema=False)
async def source_file(path: str) -> PlainTextResponse:
    """受控读取 data/raw/ 下的源文件，供前端点击溯源。"""
    if not path or not path.strip():
        raise HTTPException(status_code=400, detail="缺少 path 参数")
    try:
        target = resolve_path(path).resolve()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="路径无效") from exc
    raw_root = RAW_DIR.resolve()
    if not target.is_relative_to(raw_root):
        raise HTTPException(status_code=403, detail="仅允许查看 data/raw/ 下的资料")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="源文件不存在")
    try:
        content = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise HTTPException(status_code=500, detail="读取源文件失败") from exc
    return PlainTextResponse(
        content,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": "inline"},
    )


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    path = WEB_DIR / "index.html"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Web 页面缺失：web/index.html")
    return FileResponse(path, media_type="text/html; charset=utf-8")
