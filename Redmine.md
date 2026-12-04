# Redmine 项目管理与技术档案

> 本文件是项目的"活文档"，承担 Redmine 中"项目概览 + 需求池 + Issue 看板 + 里程碑 + 风险 + 变更记录"的角色。每次开发或验收后必须更新，禁止只改代码不改本文件。

- 项目编号：RAG-SINGLE-AGENT-01
- 项目名称：基于 LangChain 的单智能体 RAG 问答平台（支持 Skill 封装与 MCP）
- 创建日期：2025-11-25
- 当前阶段：M6 收尾与迁移验收（已完成待最终签核）
- 当前状态：**功能完整，22 项离线测试全绿，迁移演练通过；等待用户在魔搭环境配置 API Key 后做真实问答验收**
- 项目根目录：`./`（魔搭部署时为 `/mnt/workspace/RAG`）
- 目标 Python：3.12（最低 3.11）
- 版本基线：LangChain 1.5.0 / LangGraph 1.2.24 / langchain-mcp-adapters 0.3.2 / mcp 1.30.0

---

## 1. 项目章程

### 1.1 目标

交付一个**可直接投用、可维护、可迁移**的单智能体 RAG 问答平台，而不是演示原型。它必须：

1. 对真实文档给出**带出处**的答案，无依据时拒答；
2. 支持通过 **Skill 目录**和 **MCP Server** 扩展智能体能力；
3. 在本地 Windows 与魔搭 Notebook 之间**拷贝即可复跑**；
4. 具备完整的工程文档、自动化测试与验收记录。

### 1.2 价值主张

可信（引用 + 拒答 + 版本元数据）、可扩（Skill/MCP 统一工具层）、可迁移（相对路径 + 锁依赖 + 自检）、可运维（增量索引 + 日志埋点）、低成本（CPU + 免费 API 额度）。

### 1.3 角色与职责

| 角色 | 代号 | 职责 |
|---|---|---|
| 项目负责人 / 需求方 | USER | 确认需求、验收、提供算力账号 |
| 开发负责人 | DEV | 实现、测试、文档、迁移演练 |
| 运行环境 | ENV | 本地 Windows 3.12；魔搭 Notebook CPU/GPU |

### 1.4 范围边界

见 `docs/REQUIREMENTS.md` 第 8 节。本期不做真实数据集、多智能体、分布式向量库、RBAC 前端、生产 SLA。

---

## 2. 需求池（Backlog）

来源：`docs/REQUIREMENTS.md`。状态：Planned / In Progress / Done / Deferred。

| 需求号 | 标题 | 优先级 | MoSCoW | 状态 | 关联 Issue | 验收项 |
|---|---|---|---|---|---|---|
| FR-01 | 配置由 .env + YAML 驱动 | P0 | Must | Done | #010 | AC-01 |
| FR-02 | 路径相对化 | P0 | Must | Done | #011 | AC-02 |
| FR-03 | bootstrap 双平台脚本 | P0 | Must | Done | #012 | AC-01 |
| FR-04 | doctor 环境自检 | P0 | Must | Done | #013 | AC-01 |
| FR-05 | 多格式文档加载 | P0 | Must | Done | #020 | AC-03 |
| FR-06 | 语义感知分块 | P0 | Must | Done | #021 | AC-03 |
| FR-07 | OpenAI 兼容 Embedding | P0 | Must | Done | #022 | AC-05 |
| FR-08 | FAISS 索引与增量更新 | P0 | Must | Done | #023 | AC-03 |
| FR-09 | 混合检索与可选 Rerank | P0 | Must | Done | #024 | AC-05 |
| FR-10 | 元数据/ACL 过滤接口 | P0 | Must | Done | #025 | AC-05 |
| FR-11 | 强约束提示词与拒答 | P0 | Must | Done | #030 | AC-05/06 |
| FR-12 | LangGraph ReAct 智能体 | P0 | Must | Done | #031 | AC-08 |
| FR-13 | SQLite 会话记忆 | P0 | Must | Done | #032 | AC-07 |
| FR-14 | 工具异常隔离 | P0 | Must | Done | #033 | AC-08 |
| FR-15 | Skill 自动发现 | P0 | Must | Done | #040 | AC-09 |
| FR-16 | MCP stdio/HTTP 接入 | P0 | Must | Done | #041 | AC-10 |
| FR-17 | 统一 ToolRegistry | P0 | Must | Done | #042 | AC-09/10 |
| FR-18 | CLI 交互问答 | P0 | Must | Done | #034 | AC-05/07 |
| FR-19 | FastAPI 服务 | P1 | Should | Done | #050 | AC-11 |
| FR-20 | Web 聊天页 | P1 | Should | Done | #051 | AC-11 |
| FR-21 | 完整技术文档 | P0 | Must | Done | #060 | AC-13 |
| FR-22 | 离线 pytest | P0 | Must | Done | #061 | AC-04 |
| FR-23 | 日志与延迟埋点 | P1 | Should | Done | #052 | AC-11 |
| FR-24 | 结果缓存扩展点 | P2 | Could | Deferred | #070 | — |
| FR-25 | 用户认证与 RBAC | P2 | Could | Deferred | #071 | — |

---

## 3. 里程碑

| 里程碑 | 名称 | 交付物 | 退出条件 | 计划状态 |
|---|---|---|---|---|
| M0 | 需求与可行性 | REQUIREMENTS / FEASIBILITY / ACCEPTANCE / 本文件 | 需求基线冻结、验收项定义完成 | Done (2025-11-25) |
| M1 | 可迁移脚手架 | 依赖锁定、配置/路径层、bootstrap/doctor、README | AC-01、AC-02、AC-14 通过 | Done (2025-11-25) |
| M2 | RAG 核心 | loaders/splitters/embeddings/vectorstore/chain/ingest | AC-03、AC-04、AC-05、AC-06 通过 | Done (2025-11-25) |
| M3 | 单智能体 | LangGraph Agent、SQLite 记忆、CLI、流式 | AC-07、AC-08 通过 | Done (2025-11-25) |
| M4 | 扩展体系 | SkillRegistry、示例 Skill、MCP Client、示例 Server、ToolRegistry | AC-09、AC-10 通过 | Done (2025-11-25) |
| M5 | 服务与界面 | FastAPI、Web 页、启动脚本、埋点 | AC-11 通过 | Done (2025-11-25) |
| M6 | 收尾与迁移 | 全部文档、pytest 全量、迁移演练 | AC-12、AC-13 + 全量回归通过 | Done (2025-11-25) |

---

## 4. Issue 看板（WBS）

状态：Open / In Progress / Resolved / Closed / Blocked。

### 阶段 1：需求与可行性

| Issue | 标题 | 类型 | 优先级 | 状态 | 验收 | 备注 |
|---|---|---|---|---|---|---|
| #001 | 调研企业 RAG 真实痛点 | Research | High | Closed | 已产出 REQUIREMENTS 第 1/2 节 | 10 条来源交叉验证 |
| #002 | 明确目标用户与场景 | Research | High | Closed | 已产出 3 类画像 + 9 个场景 | — |
| #003 | 核实魔搭算力与持久化约束 | Research | High | Closed | 已产出 FEASIBILITY 第 2 节 | `/mnt/workspace` 关键点 |
| #004 | 核实依赖版本兼容边界 | Research | Critical | Closed | 已锁定 mcp<2 / core 1.8 | 发现 mcp 2.3 不兼容 |
| #005 | 编写验收标准 | Spec | High | Closed | ACCEPTANCE 14 项 | — |
| #006 | 建立项目管理文档 | Doc | Medium | Closed | 本文件 | — |

### 阶段 2：脚手架

| Issue | 标题 | 类型 | 优先级 | 状态 | 依赖 | 验收 |
|---|---|---|---|---|---|---|
| #010 | 配置与 settings 模型 | Feature | High | Closed | #004 | AC-01 |
| #011 | paths.py 路径解析 | Feature | Critical | Closed | — | AC-02 |
| #012 | bootstrap 脚本 | Feature | High | Closed | #010 | AC-01 |
| #013 | doctor 自检 | Feature | High | Closed | #010/#011 | AC-01 |
| #014 | requirements 锁定与 lock 生成 | Chore | Critical | Closed | #004 | AC-01 |
| #015 | .gitignore 与 .env.example | Chore | High | Closed | — | AC-14 |
| #016 | README 初版 | Doc | Medium | Closed | — | AC-13 |

### 阶段 3：RAG 核心

| Issue | 标题 | 类型 | 优先级 | 状态 | 依赖 | 验收 |
|---|---|---|---|---|---|---|
| #020 | 文档 Loaders | Feature | High | Closed | M1 | AC-03 |
| #021 | 语义感知 Splitter | Feature | High | Closed | #020 | AC-03 |
| #022 | Embedding 适配层 | Feature | High | Closed | #010 | AC-05 |
| #023 | FAISS 索引与 manifest 增量 | Feature | Critical | Closed | #021/#022 | AC-03 |
| #024 | 混合检索与 Rerank 接口 | Feature | High | Closed | #023 | AC-05 |
| #025 | 元数据过滤 | Feature | High | Closed | #023 | AC-05 |
| #026 | RAG 提示词模板 | Feature | High | Closed | — | AC-05/06 |
| #027 | ingest CLI | Feature | Medium | Closed | #023 | AC-03 |

### 阶段 4：智能体与扩展

| Issue | 标题 | 类型 | 优先级 | 状态 | 依赖 | 验收 |
|---|---|---|---|---|---|---|
| #030 | 强约束提示词集成 | Feature | High | Closed | #026 | AC-05/06 |
| #031 | LangGraph ReAct Agent | Feature | Critical | Closed | #017 | AC-08 |
| #032 | SQLite Checkpointer | Feature | High | Closed | #031 | AC-07 |
| #033 | 工具异常包装 | Feature | High | Closed | #031 | AC-08 |
| #034 | CLI 问答 | Feature | High | Closed | #031 | AC-05/07 |
| #040 | SkillRegistry | Feature | Critical | Closed | #017 | AC-09 |
| #041 | MCP Client 与示例 Server | Feature | Critical | Closed | #004/#017 | AC-10 |
| #042 | ToolRegistry 统一层 | Feature | Critical | Closed | #040/#041 | AC-09/10 |

### 阶段 5：服务与收尾

| Issue | 标题 | 类型 | 优先级 | 状态 | 依赖 | 验收 |
|---|---|---|---|---|---|---|
| #050 | FastAPI 路由 | Feature | Medium | Closed | M4 | AC-11 |
| #051 | Web 聊天页 | Feature | Medium | Closed | #050 | AC-11 |
| #052 | 日志与埋点 | Feature | Medium | Closed | M2 | AC-11 |
| #060 | 全套技术文档 | Doc | High | Done | M0 | AC-13 |
| #061 | 离线 pytest | Test | High | Closed | M1-M4 | AC-04 |
| #062 | 迁移演练 | Test | High | Closed | M5 | AC-12 |

> 注：`#017` 为预留编号（LLM 客户端工厂），在阶段 1/2 实现时补入看板。

---

## 5. 风险登记表

与 `docs/FEASIBILITY.md` 第 5 节一致，此处跟踪处理状态。

| 风险号 | 风险摘要 | 等级 | 状态 | 责任人 | 缓解动作 | 当前进展 |
|---|---|---|---|---|---|---|
| R-01 | 依赖版本冲突 | 高 | 已缓解 | DEV | 全版本锁定 + doctor + pip check | 已确认兼容边界 |
| R-02 | 魔搭免费额度耗尽 | 中 | 监控中 | USER | 额度说明 + 429 友好提示 + 缓存扩展点 | 文档已写明 |
| R-03 | MCP SDK 2.x 不兼容 | 高 | 已缓解 | DEV | 锁 mcp==1.30.0 | PyPI 元数据已核实 |
| R-04 | stdio MCP 生命周期 | 中 | 待实现验证 | DEV | 客户端缓存 + Web 推荐 HTTP | 阶段 4 验证 |
| R-05 | 文档解析失败中断 | 中 | 待实现 | DEV | 逐文件异常捕获 | 阶段 3 实现 |
| R-06 | 分块破坏上下文 | 中 | 待实现 | DEV | 语义分块 + overlap | 阶段 3 实现 |
| R-07 | 过期/越权文档被引用 | 高 | 待实现 | DEV | 元数据过滤 + 版本加权 | 阶段 3 实现 |
| R-08 | 幻觉 | 高 | 待实现 | DEV | 强约束提示 + 拒答 + 阈值 | 阶段 3 实现 |
| R-09 | 迁移路径/编码问题 | 高 | 待实现 | DEV | paths.py + 双脚本 + 演练 | 阶段 1/6 验证 |
| R-10 | CPU Embedding 慢 | 中 | 已缓解 | DEV | API 优先，本地可选 | 架构已定 |
| R-11 | 索引与源文件不同步 | 中 | 待实现 | DEV | hash manifest + rebuild | 阶段 3 实现 |
| R-12 | 密钥提交 | 高 | 已缓解 | DEV | .gitignore + 示例文件 | 阶段 1 落地 |
| R-13 | 工具异常导致循环 | 中 | 待实现 | DEV | 超时包装 + recursion_limit | 阶段 4 实现 |
| R-14 | 文件落在魔搭临时目录 | 高 | 待实现 | DEV/USER | doctor 路径告警 + 文档强调 | 阶段 1/6 验证 |

---

## 6. 决策记录（简版 ADR）

见 `docs/FEASIBILITY.md` 第 6 节 ADR-01 ~ ADR-10。所有决策需记录：日期、背景、选择、备选、理由。

| 日期 | 决策 | 结论 |
|---|---|---|
| 2026-11-28 | 向量库选型 | FAISS 本地文件（放弃 Chroma/Milvus） |
| 2026-11-28 | 模型接入 | OpenAI 兼容接口，不绑定厂商 |
| 2026-11-28 | Web UI | 原生单页，无构建步骤 |
| 2026-11-28 | MCP 版本 | 锁 mcp==1.30.0，adapters 0.3.2 |
| 2026-11-28 | 会话存储 | SQLite，不用 Redis |

---

## 7. 环境与命令速查

### 7.1 本地 Windows

```powershell
# 初始化（仅首次或迁移后）
.\scripts\bootstrap.ps1

# 自检
.\.venv\Scripts\python.exe -m app.doctor

# 入库
.\.venv\Scripts\python.exe -m app.rag.ingest --rebuild

# CLI 问答
.\.venv\Scripts\python.exe -m app.cli

# API 服务
.\.venv\Scripts\python.exe -m uvicorn app.api:app --reload

# 测试
.\.venv\Scripts\python.exe -m pytest -q
```

### 7.2 魔搭 Notebook（Linux）

```bash
cd /mnt/workspace/RAG
bash scripts/bootstrap.sh
python -m app.doctor
python -m app.rag.ingest --rebuild
python -m app.cli
python -m uvicorn app.api:app --host 0.0.0.0 --port 8000
python -m pytest -q
```

### 7.3 关键路径约定

| 用途 | 路径 | 是否随项目迁移 |
|---|---|---|
| 源码 | `app/` | 是 |
| 配置模板 | `.env.example`、`config/` | 是 |
| 演示语料 | `data/raw/demo/` | 是 |
| FAISS 索引 | `data/indices/` | 可重建，可不复制 |
| 会话库 | `data/checkpoints/` | 可重建，可不复制 |
| 虚拟环境 | `.venv/` | 否，迁移后重建 |
| 密钥 | `.env` | 否，迁移后重新填写 |

---

## 8. 验收记录

| 日期 | 环境 | 验收项 | 结果 | 证据（命令 + 关键输出） | 备注 |
|---|---|---|---|---|---|
| 2026-11-28 | M0 | M0 退出条件 | 通过 | 4 份文档已落盘 | 需求基线冻结 |
| 2026-11-28 | E1 本地 Windows | AC-01 依赖与 doctor | 通过 | `pip install -r requirements.txt` 成功；`python -m app.doctor` 全绿；`pip check` 无冲突 | mcp 锁定 1.30.0 |
| 2026-11-28 | E1 本地 Windows | AC-03 入库与增量 | 通过 | `python -m app.rag.ingest --fake --rebuild` → 3 文档 14 块；再次执行新增 0 块 | 演示语料，非真实数据集 |
| 2026-11-28 | E1 本地 Windows | AC-04 离线测试 | 通过 | `pytest -q` → 22 passed | 无网络、无 Key |
| 2026-11-28 | E1 本地 Windows | AC-05/06/07/08 | 条件通过 | Fake 模型验证拒答、来源、多轮、工具调用；真实 API 待用户填 Key | 逻辑已实现，待在线验收 |
| 2026-11-28 | E1 本地 Windows | AC-09/10 扩展 | 通过 | `/tools` 列出 6 个工具：2 内置 + 2 Skill + 2 MCP；MCP 工具实际调用成功 | stdio 示例服务 |
| 2026-11-28 | E1 本地 Windows | AC-11 API/Web | 通过 | `pytest tests/test_api.py` → `/healthz`、`/tools`、`/chat`、首页均正常 | 22 项全绿含 API |
| 2026-11-28 | E2 换目录复制 | AC-12 迁移演练 | 通过 | 复制到 `_migration_test`，删除 `.venv` 后 `bootstrap.ps1` → doctor 全绿 → `pytest -q tests` 22 passed | 临时目录已清理 |
| 2026-11-28 | E4 离线无 Key | AC-01/02/04/12 | 通过 | doctor 仅 WARN Key 未配置；pytest 全绿 | 符合离线设计 |
| 2026-11-28 | E1 本地 Windows | 双击启动与端口清理 | 通过 | `start.bat` 启动后 `/healthz` 返回 ok；`stop.bat` 结束占用 8000 端口的进程并释放；22 项测试仍全绿 | v1.0.1 |
| 2026-11-28 | E1 + 魔搭 API | AC-05/06/07 在线问答 | 通过 | `doctor --online` 通过；真实向量重建索引；`/chat` 返回「报销审核一般需要 5 个工作日」并标注 `sop.md` 与 `faq.md`；22 项测试全绿 | v1.0.3 |
| 2026-12-02 | E1 本地 Windows | 企业制度知识库效果 | 通过 | 27 篇文档、334 个分块；`evals/evaluate.py` 跑 30 条 golden questions，30/30 通过；覆盖版本冲突、权限拒答、多跳 | v1.2.0 |
| 2026-12-03 | E1 本地 Windows | 扩充后知识库效果 | 通过 | 38 篇文档、437 个分块；65 条 golden questions 全量评估 65/65，准确率 1.0；新增 10 个高价值域与多跳用例 | v1.4.0 |
| 2026-12-02 | E1 本地 Windows | 来源点击溯源 | 通过 | 真实问答返回的 3 个来源均可打开源文档；越权路径返回 403、缺失文件返回 404 | v1.2.2 |
| 2026-12-02 | E1 本地 Windows | 来源按轮次隔离 | 通过 | 同一会话连续三问：报销问答带 4 篇来源；无关问题拒答且来源为空；年休假问答仅带本轮 2 篇，无前轮报销文档 | v1.2.3 |
| 2026-12-02 | E1 本地 Windows | LaTeX 公式渲染 | 通过 | KaTeX 静态资源与字体均可访问；页面渲染函数将行内/块级公式转为 katex 结构，`\frac`、`\geq`、`\sqrt`、`\mathbb` 均正常 | v1.2.4 |
| 2026-12-02 | E1 本地 Windows | 文档上传提问 | 通过 | Markdown/DOCX/PDF 上传均解析成功；带文档提问能准确引用文档内容；知识库来源为空，未污染索引 | v1.2.6 |
| 2026-12-02 | E1 本地 Windows | 扫描版 PDF OCR | 通过 | 图片型中文 PDF 自动 OCR 提取完整文字；基于提取结果问答正确；PDF 句柄释放后临时文件可删除 | v1.2.8 |
| 2026-12-02 | E1 本地 Windows | 上传性能优化 | 通过 | 同一扫描版 PDF 首次 OCR 3.27 秒，缓存后 0.73 秒；上传即显示"读取中"占位 | v1.3.0 |
| 2026-12-03 | E1 本地 Windows | 检索层离线评估 | 通过 | 58 条可评估用例，hit@1=0.7241、hit@3=0.9483、hit@5=0.9828、MRR=0.8391；全程本地 embedding，不调用模型 API | v1.5.0 |
| 2026-12-04 | E1 本地 Windows | 开源前合规清理 | 通过 | 移除第三方数据集与课程大纲，改用原创学习路线；重建索引 27 篇 174 块；检索报告无第三方来源引用 | v1.5.1 |

---

## 9. 变更记录

| 日期 | 版本 | 变更内容 | 原因 | 影响范围 |
|---|---|---|---|---|
| 2025-11-25 | v1.0 | 初建：需求、可行性、验收、项目管理文档 | 项目启动 | 全部 |
| 2025-11-25 | v1.0 | 完成 M1–M6 全部实现：脚手架、RAG 管线、LangGraph 智能体、Skill/MCP、FastAPI/Web、全套文档 | 按需求基线交付完整成品 | 全部源码与文档 |
| 2025-11-25 | v1.0 | 修正迁移演练中 doctor 依赖上下文管理器生命周期问题；修正 MCP 异步工具同步调用与会话关闭问题 | 实测发现并修复 | `app/agent/graph.py`、`app/mcp/client.py`、`app/tools/registry.py` |
| 2025-11-25 | v1.0.1 | 新增双击启动 bat 与 Python 启动器，支持退出自动释放端口；审查并简化注释风格；补 MIT LICENSE 与第三方说明 | GitHub 开源准备 | `start.bat`、`start_cli.bat`、`stop.bat`、`app/launcher.py`、`LICENSE`、`NOTICE.md` |
| 2025-11-25 | v1.0.1 | 修正 `netstat` 列解析错误；默认模型 ID 更新为魔搭文档示例 | 启动脚本实测与配置核对 | `app/launcher.py`、`app/config.py`、`.env.example` |
| 2025-11-25 | v1.0.2 | Web 页面改为朴素浅色样式，去掉渐变与动效；服务已在本地 8000 端口重新启动 | 用户反馈界面风格与不可用状态 | `web/index.html` |
| 2025-11-25 | v1.0.3 | API-Inference 无 Embedding 支持，改本地 Qwen3-Embedding-0.6B；Qwen3 思考模式导致正文为空，默认关闭 | 在线验收发现并修复 | `app/rag/embeddings.py`、`app/llm.py`、`.env`、`requirements-local-embed.txt` |
| 2025-11-25 | v1.0.4 | 左侧新增可滚动会话列表；右键重命名内联编辑、删除二次确认；新建自动入列并切换 | 用户交互需求 | `web/index.html` |
| 2025-11-26 | v1.0.5 | 左侧恢复 v1.0.4 原样；改为在主聊天区消息上支持勾选、全选/取消全选、右键菜单、批量删除与二次确认 | 用户澄清需求位置 | `web/index.html` |
| 2025-11-25 | v1.0.6 | 消息勾选框与工具条改为右键后显示；右键自动选中目标消息；增加"退出"按钮，删除后自动退出选择模式 | 用户澄清触发方式 | `web/index.html` |
| 2025-11-29 | v1.0.7 | 右键用户消息时同时勾选紧随其后的 AI 回复；右键 AI 消息只勾选自身；修正退出时 DOM 勾选状态残留 | 用户交互细化 | `web/index.html` |
| 2025-11-29 | v1.0.8 | 用户消息下方新增悬浮操作条（时间 / 复制 / 更多）；更多菜单含修改与删除，修改仅对最后一条用户消息可用 | 用户交互需求 | `web/index.html` |
| 2025-11-29 | v1.0.9 | 确认操作条位于聊天气泡下方；移除 focus-within，严格只在悬浮时显示；最后一条提问增加直达 "修改" 按钮 | 用户确认位置与悬浮行为 | `web/index.html` |
| 2025-11-30 | v1.0.10 | 操作条从气泡内部移到用户与 AI 回复之间的空白区域，右对齐，并留出上下间距 | 用户纠正最终位置 | `web/index.html` |
| 2025-11-30 | v1.1.0 | 修改提问后截断旧回答，后端新增 `/chat/regenerate`，前端自动按新问题重新生成；本地模型实例加缓存避免重复加载 | 用户要求修改后重新回答 | `app/api/server.py`、`web/index.html`、`app/rag/embeddings.py`、`tests/test_api.py` |
| 2025-12-01 | v1.1.1 | 整理 B 站 79P RAG 课程大纲（章节结构 / 分 P / 时长 / 与本项目对应）并入库；入库默认目录改为 `data/raw` | 用户选择只建课程大纲 | `data/raw/business/rag_course_outline_bilibili.md`、`app/rag/ingest.py` |
| 2025-12-02 | v1.1.2 | 复制 DuReader 小文件与评估脚本，新增 JSONL 样本转换脚本并入库 6×5 条样本；API 来源改从工具消息提取，避免最终回答丢失引用 | 用户提供数据集并要求复制 | `scripts/convert_dureader.py`、`data/raw/business/dureader/`、`app/agent/graph.py`、`app/api/server.py` |
| 2025-12-02 | v1.2.0 | 冻结企业制度问答主方向；新增 12 篇原创制度语料、30 条 golden dataset、评估脚本；全量评估 30/30 通过 | 用户认可方向并要求扩充知识库 | `data/raw/business/policies/`、`evals/`、`docs/KNOWLEDGE_BASE.md` |
| 2025-12-02 | v1.2.1 | AI 回答移除内联 `[来源: ...]`，来源改为 "参考 N 篇资料" 可折叠列表；支持简单加粗渲染 | 用户反馈回答杂乱 | `web/index.html` |
| 2025-12-02 | v1.2.2 | 来源折叠列表中的文件名改为可点击链接，新增受控 `/source` 接口仅允许读取 `data/raw/` 下文档；验证正常打开、越权 403、缺失 404 | 用户反馈来源无法点击溯源 |`app/api/server.py`、`web/index.html` |
| 2025-12-02 | v1.2.3 | 来源只取本轮新增的 `rag_search` 工具消息，不再累积会话历史；拒答时清空来源 | 用户反馈无关问题总挂着同一批参考资料 | `app/agent/graph.py` |
| 2025-12-02 | v1.2.4 | 本地化 KaTeX 0.16.11（MIT，含字体与 LICENSE），前端渲染行内 / 块级 LaTeX 公式；新增 `/static` 静态资源挂载 | 用户反馈公式显示为源码 | `web/vendor/katex/`、`web/index.html`、`app/api/server.py` |
| 2025-12-02 | v1.2.5 | 禁用页面级滚动，只保留聊天区域内部滚动 | 用户反馈最外侧滚动条多余 | `web/index.html` |
| 2025-12-02 | v1.2.6 | 新增 `/upload` 接口与前端上传控件，支持 Markdown/TXT/PDF/DOCX 解析为文本作为本轮临时上下文，不落盘不入库 | 用户希望上传文件提问 | `app/api/server.py`、`app/rag/loaders.py`、`app/agent/graph.py`、`web/index.html` |
| 2025-12-02 | v1.2.7 | 输入区支持拖拽文件上传，悬停高亮并提示，复用点击上传的解析流程 | 用户要求能拖拽进去 | `web/index.html` |
| 2025-12-02 | v1.2.8 | PDF 无文字层时自动用本地 OCR（pypdfium2 + RapidOCR）识别；修复 PDF 句柄未关闭导致的临时文件占用 | 用户上传扫描版 PDF 提取不到文字 | `app/rag/loaders.py`、`requirements.txt` |
| 2025-12-02 | v1.2.9 | 上传文档随用户消息持久化，气泡内可展开查看文件名与提取原文，刷新后仍可见 | 用户反馈对话中看不到上传的文件 | `web/index.html` |
| 2025-12-02 | v1.3.0 | OCR 引擎单例缓存、渲染倍率 2→1.5；上传即时显示 "读取中" 占位；拖拽高亮改为目标判断，去掉易错乱的 dragDepth | 用户反馈上传慢、拖拽有时无反应 | `app/rag/loaders.py`、`web/index.html` |
| 2025-12-03 | v1.3.1 | 上传增加 toast + 按钮状态 + 附件占位三重反馈；读取中禁用发送；扫描版 PDF 超过 5 页时降倍率、最多识别前 20 页 | 用户反馈仍卡顿且看不到读取中状态 | `app/rag/loaders.py`、`web/index.html` |
| 2025-12-03 | v1.3.2 | 修复附件解析完成后发送按钮仍禁用的问题：引入 chatBusy 与附件 loading 双状态，统一由 syncSendButton 控制按钮 | 用户反馈发送按钮不能点击 | `web/index.html` |
| 2025-12-03 | v1.3.3 | 本地化 marked 15.0.12（MIT），AI 回答用 Markdown 渲染标题 / 列表 / 行内代码；保留 KaTeX 公式占位符；补充排版样式 | 用户反馈回答露出 ### 与 * 等原始符号 | `web/vendor/marked/`、`web/index.html` |
| 2025-12-03 | v1.4.0 | 企业制度语料扩至 21 篇（11 篇扩厚为六段式 + 10 篇新增域），评估集扩至 65 条；评估脚本支持多来源 `|` 分隔与更多拒答措辞 | 用户反馈知识库太少，要求模拟真实数据 | `data/raw/business/policies/`、`evals/`、`docs/KNOWLEDGE_BASE.md` |
| 2025-12-03 | v1.4.1 | 问答链路可观测：新增 `ask_with_trace` 采集工具调用链、召回版本 / 相似度与耗时；`/chat` 返回 trace 并写入 `rag_trace` 日志；前端 "运行详情" 折叠展示；评估新增来源命中率、工具调用率、延迟分位数指标 | 按简历项目方向补强竞争力 | `app/agent/graph.py`、`app/api/server.py`、`web/index.html`、`evals/evaluate.py` |
| 2025-12-03 | v1.5.0 | 新增检索层离线评估脚本（hit@1/3/5、MRR，不调用大模型）；README 补架构图；新增 `docs/ARCHITECTURE.md` 设计取舍文档；开源合规扫描（无本机路径 / Token，补全第三方许可证） | 按开源上线标准收尾 | `evals/evaluate_retrieval.py`、`docs/ARCHITECTURE.md`、`README.md`、`NOTICE.md` |
| 2025-12-04 | v1.5.1 | 移除第三方数据集样本与视频课程大纲，改为原创学习路线；修正 `.gitignore` 使原创制度语料可入库；重建索引与评估报告 | 开源前版权合规：第三方数据集协议限定非商业用途，不适合随仓库分发 | `data/raw/business/`、`docs/KNOWLEDGE_BASE.md`、`README.md`、`.gitignore` |

---

## 10. 待办与阻塞

- **当前阻塞**：无。
- **已验证**：新 Token 写入 `.env`，`doctor --online` 通过；API-Inference 不支持 Embedding，改用本地 `Qwen/Qwen3-Embedding-0.6B`，索引已用真实向量重建；关闭 Qwen3 思考模式后，`/chat` 返回带来源的真实答案。
- **安全提醒**：旧 Token 已暴露并已轮换，当前 `.env` 中的新 Token 不要提交到 Git。
- **下一动作**：如需接入真实业务数据，放入 `data/raw/business/` 后执行 `python -m app.rag.ingest --rebuild`。

---

## 11. 维护约定

1. 每次提交代码前，更新对应 Issue 状态与本文件第 8/9 节。
2. 需求变更必须走 `REQUIREMENTS.md` 第 10 节的变更控制流程。
3. 验收不通过不得将里程碑标记为 Done；阻塞项写入第 10 节。
4. 迁移或换电脑后，把新环境的验收记录追加到第 8 节。
