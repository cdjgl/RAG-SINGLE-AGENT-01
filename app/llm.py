"""创建 ChatOpenAI 与 Embeddings，支持注入 Fake 模型。"""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_openai import ChatOpenAI

from .config import Settings, get_settings


def build_chat_model(
    settings: Settings | None = None,
    *,
    streaming: bool = False,
    max_tokens: int | None = None,
) -> BaseChatModel:
    settings = settings or get_settings()
    if not settings.openai_api_key.strip():
        raise RuntimeError(
            "未配置 OPENAI_API_KEY。请复制 .env.example 为 .env 并填写；"
            "离线测试请使用 FakeListChatModel，不会发起网络请求。"
        )
    extra_body: dict[str, object] | None = None
    if "Qwen3" in settings.llm_model:
        extra_body = {"enable_thinking": settings.enable_thinking}

    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        temperature=settings.temperature,
        max_tokens=max_tokens or settings.max_tokens,
        streaming=streaming,
        max_retries=1,
        timeout=60,
        extra_body=extra_body,
    )


class OfflineDemoChatModel(FakeListChatModel):
    """离线演示模型：允许 bind_tools，但直接返回预设文本，不发起工具调用。"""

    def bind_tools(self, tools: list, **kwargs) -> "OfflineDemoChatModel":  # type: ignore[override]
        return self


def build_fake_chat_model(responses: list[str] | None = None) -> BaseChatModel:
    """离线测试用：按序返回预设回复，不发网络请求。"""
    return OfflineDemoChatModel(
        responses=responses
        or [
            "[来源: data/raw/demo/sop.md] 根据现有资料，答案为示例内容。"
        ]
    )
