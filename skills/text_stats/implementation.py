import re

from langchain_core.tools import tool


@tool
def text_stats(text: str) -> str:
    """统计给定文本的字符数、英文/数字词数与行数。"""
    words = re.findall(r"\b\w+\b", text)
    lines = text.splitlines()
    return f"字符数：{len(text)}，词数：{len(words)}，行数：{len(lines)}"
