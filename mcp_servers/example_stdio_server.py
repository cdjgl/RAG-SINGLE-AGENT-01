"""示例 MCP Server（stdio 传输）。

仅使用 mcp 1.x 稳定 API；由 config/mcp_servers.yaml 启用。
"""

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("example")


@mcp.tool()
def text_length(text: str) -> str:
    """返回输入文本的字符数。"""
    return f"字符数：{len(text)}"


@mcp.tool()
def echo(text: str) -> str:
    """原样回显输入文本。"""
    return text


if __name__ == "__main__":
    mcp.run(transport="stdio")
