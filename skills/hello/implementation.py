from langchain_core.tools import tool


@tool
def hello(name: str = "世界") -> str:
    """向指定对象问好。"""
    return f"你好，{name}！这条消息来自通过 Skill 封装的能力。"
