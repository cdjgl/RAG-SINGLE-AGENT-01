"""内置工具：计算器、当前时间、知识库检索。"""

from __future__ import annotations

import ast
import operator
from datetime import datetime

from langchain_core.tools import BaseTool, tool

from ..rag.chain import RAGChain

_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("仅支持 + - * / % ** 与括号的数字表达式")


@tool
def calculator(expression: str) -> str:
    """计算数学表达式，例如 (12+8)*3。只支持数字和基本运算符。"""
    tree = ast.parse(expression, mode="eval")
    result = _safe_eval(tree.body)
    return f"{result:g}"


@tool
def current_time() -> str:
    """返回当前本地日期和时间，格式为 YYYY-MM-DD HH:MM:SS。"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_rag_search_tool(chain: RAGChain) -> BaseTool:
    @tool("rag_search")
    def rag_search(query: str, acl: str = "public") -> str:
        """检索本地知识库并回答业务问题。返回答案与来源；无依据时会明确拒答。"""
        filters = {"acl": [acl]} if acl else None
        result = chain.answer(query, filters=filters)
        if result.rejected or not result.sources:
            return result.answer
        sources = "\n".join(
            f"- {item['source']}（版本 {item['version']}，相似度 {item['score']:.3f}）"
            for item in result.sources
        )
        return f"{result.answer}\n\n参考来源：\n{sources}"

    return rag_search
