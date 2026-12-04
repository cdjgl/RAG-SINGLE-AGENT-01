# 第三方说明

本项目代码与文档为原创建模实现，未复制 ModelScope 文档中的示例代码。
ModelScope API-Inference 仅作为 OpenAI 兼容接口的配置参考使用，相关服务条款由 ModelScope 提供。

依赖包通过 `requirements.txt` 安装，各自许可证以发行包内文件为准。主要依赖：

| 包 | 常见许可证 |
|---|---|
| langchain / langchain-core / langchain-openai / langchain-community | MIT |
| langgraph / langgraph-checkpoint-sqlite | MIT |
| langchain-mcp-adapters | MIT |
| mcp (Python SDK) | MIT |
| faiss-cpu / rank-bm25 | MIT |
| fastapi / pydantic / pydantic-settings / PyYAML | MIT |
| uvicorn / httpx / python-dotenv / pypdf | BSD 风格 |
| python-docx | MIT |
| pypdfium2 | Apache-2.0 / BSD 风格 |
| rapidocr-onnxruntime | Apache-2.0 |

前端目录 `web/vendor/` 内置以下第三方资源，许可证文件与资源同目录：

| 资源 | 版本 | 许可证 |
|---|---|---|
| KaTeX | 0.16.11 | MIT |
| marked | 15.0.12 | MIT |

若准备商业分发，请逐项核对实际安装版本的许可证文本。

演示语料 `data/raw/demo/` 与 `data/raw/business/policies/` 均为本项目编写的原创虚构示例文本，不引用真实公司制度，可自由替换。
