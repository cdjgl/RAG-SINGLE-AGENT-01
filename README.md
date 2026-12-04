# 单智能体 RAG 问答平台（LangChain + Skill + MCP）

一个**可投用、可维护、可迁移**的本地知识问答平台：基于 LangChain 1.5 / LangGraph 1.2，支持 Skill 目录热插拔与 MCP 标准协议接入，带出处引用、无依据拒答、增量索引与 SQLite 多轮会话。本地 Windows 与魔搭 Notebook 之间拷贝文件夹即可复跑。

> 当前版本：v1.5.1（移除第三方素材，仅保留原创语料，开源就绪）
> 需求基线与技术约束见 `docs/REQUIREMENTS.md`、`docs/FEASIBILITY.md`
> 验收标准见 `docs/ACCEPTANCE.md`，项目跟踪见 `Redmine.md`

---

## 1. 快速开始

### 1.1 本地 Windows

```powershell
cd D:\你的路径\RAG
.\scripts\bootstrap.ps1
.\.venv\Scripts\python.exe -m app.doctor
```

### 1.2 魔搭 Notebook（Linux）

在 Notebook 中把项目放到**实例持久化目录** `/mnt/workspace/RAG`：

```bash
cd /mnt/workspace/RAG
bash scripts/bootstrap.sh
python -m app.doctor
```

> 重要：魔搭的账号 WorkSpace 目录只存 ipynb，从灵感流进入的临时工作区**不会被保存**。代码和数据必须放在 `/mnt/workspace`。`doctor` 会对此给出告警。

### 1.3 配置模型

复制 `.env.example` 为 `.env`（bootstrap 已自动复制），填写：

```ini
OPENAI_API_KEY=你的魔搭访问令牌
OPENAI_BASE_URL=https://api-inference.modelscope.cn/v1
LLM_MODEL=Qwen/Qwen3.5-35B-A3B
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-8B
```

模型 ID 会随平台上线下线变化，以模型页的 API-Inference 示例为准。魔搭 API-Inference **不提供 Embedding 模型**，所以向量化默认走本地模型 `Qwen/Qwen3-Embedding-0.6B`；首次入库会自动下载到 `models/`（约 1.2GB）。如需换机器，可复制该目录省去下载。

不填 Key 也能运行 `doctor` 与全部 `pytest`（离线模式），只是无法真实问答。魔搭免费推理每日约 2000 次、单模型另有上限、超额 429、无生产 SLA；生产环境请换成有 SLA 的服务。

Token 只放在本地 `.env`，不要提交到 Git。如果 Token 曾粘贴到聊天、截图或公开仓库，请立刻到魔搭后台重置。

---

## 2. 架构

```text
                         ┌──────────────┐
                         │  Web / CLI   │
                         └──────┬───────┘
                                │ HTTP
                         ┌──────▼───────┐
                         │   FastAPI    │
                         │  /chat /upload│
                         └──────┬───────┘
                                │
                    ┌───────────▼───────────┐
                    │  LangGraph ReAct Agent │
                    │  agent ⇄ tools 循环    │
                    └────┬──────────────┬────┘
                         │              │
              ┌──────────▼─────┐  ┌─────▼──────────┐
              │  ToolRegistry  │  │ SqliteSaver    │
              │ 内置/Skill/MCP │  │ 多轮会话记忆   │
              └──────────┬─────┘  └────────────────┘
                         │
              ┌──────────▼─────┐
              │   rag_search   │
              │ 检索→重排→拒答 │
              └──────────┬─────┘
                         │
    ┌────────────────────▼────────────────────┐
    │ RAGStore: FAISS 向量 + BM25 关键词混合  │
    │ 元数据过滤 / 哈希增量索引 / 相似度阈值  │
    └────────────────────┬────────────────────┘
                         │
              ┌──────────▼─────┐
              │ data/raw/      │
              │ 原创制度 + 样本 │
              └────────────────┘
```

设计取舍见 `docs/ARCHITECTURE.md`。

---

## 3. 目录结构

```text
RAG/
├── start.bat                 双击启动 Web 服务
├── start_cli.bat             双击启动命令行问答
├── stop.bat                  双击结束占用 8000 端口的进程
├── README.md                 本文件
├── Redmine.md                项目管理与技术档案
├── LICENSE / NOTICE.md       开源许可与第三方说明
├── requirements.txt          全版本锁定依赖
├── .env.example              配置模板（无密钥）
├── config/
│   ├── settings.yaml         非敏感默认配置
│   └── mcp_servers.yaml      MCP Server 清单
├── app/
│   ├── paths.py / config.py / doctor.py / launcher.py
│   ├── rag/                  RAG 管线
│   ├── agent/                LangGraph 智能体
│   ├── skills/               Skill 注册表
│   ├── mcp/                  MCP 客户端
│   ├── tools/                统一工具层
│   ├── api/                  FastAPI 服务
│   └── cli.py                命令行入口
├── skills/                   可插拔 Skill 目录
├── mcp_servers/              示例 MCP Server
├── prompts/                  提示词模板
├── data/
│   ├── raw/demo/             演示语料（非真实数据集）
│   ├── indices/              FAISS 索引（可重建）
│   ├── checkpoints/          SQLite 会话（可重建）
│   └── logs/                 日志
├── web/                      免构建聊天页面
├── tests/                    离线测试
├── scripts/                  bootstrap / run / doctor 脚本
└── docs/                     完整技术文档
```

---

## 4. 启动方式

### 4.1 双击 bat（Windows 推荐）

- `start.bat`：启动 Web 服务并打开浏览器；首次运行会自动建虚拟环境。
- `start_cli.bat`：启动命令行问答。
- `stop.bat`：结束占用 8000 端口的进程。

服务窗口关闭时会自动结束子进程并释放端口；若进程异常残留，双击 `stop.bat` 即可。

### 4.2 命令行

```powershell
# 环境自检
.\.venv\Scripts\python.exe -m app.doctor
.\.venv\Scripts\python.exe -m app.doctor --online   # 额外验证模型连通性

# 首次使用本地 Embedding：安装可选依赖（CPU 版 PyTorch）
.\scripts\install_local_embed.ps1

# 文档入库（首次会下载 Embedding 模型）
.\.venv\Scripts\python.exe -m app.rag.ingest --rebuild

# 命令行问答
.\.venv\Scripts\python.exe -m app.cli

# Web 服务（启动器带端口检查与退出清理）
.\.venv\Scripts\python.exe -m app.launcher --mode server --port 8000
# 直接跑 uvicorn 也可以，但退出时需自己确认端口已释放
.\.venv\Scripts\python.exe -m uvicorn app.api.server:app --host 0.0.0.0 --port 8000

# 停端口
.\.venv\Scripts\python.exe -m app.launcher --mode stop --port 8000

# 离线测试
.\.venv\Scripts\python.exe -m pytest -q
```

### 4.3 魔搭 Notebook（Linux）

```bash
bash scripts/bootstrap.sh
python -m app.doctor
python -m app.rag.ingest --rebuild
python -m uvicorn app.api.server:app --host 0.0.0.0 --port 8000
```

---

### 4.4 添加知识库文档

1. 把 `.md` / `.markdown` / `.txt` / `.pdf` / `.docx` 文件放到 `data/raw/business/`；
2. 建议文档开头写元信息，便于版本过滤和来源标注：

```markdown
# 文档标题
版本: v1.0
生效日期: 2026-11-30
可见范围: public
```

3. 重建索引：

```powershell
.\.venv\Scripts\python.exe -m app.rag.ingest --rebuild
```

4. 刷新页面即可提问。入库命令默认扫描 `data/raw/`（含 `demo` 和 `business`）。

仓库自带 `scripts/convert_dureader.py`，可把你本地的 JSONL 数据集抽成 Markdown。脚本只是通用转换工具，不附带任何第三方数据。使用该脚本前请自行确认数据集的授权范围。

---

## 5. 设计原则

1. **路径相对化**：所有路径由 `app/paths.py` 解析，源码中无 `C:\` 或 `/mnt/workspace` 字面量。
2. **依赖全锁定**：`requirements.txt` 固定关键版本；`mcp` 必须 `<2.0.0`（适配器 0.3.2 的硬约束）。
3. **离线可验证**：不联网、无 Key 也能跑 `doctor` 与 `pytest`。
4. **可重建产物**：`.venv`、索引、会话、日志均视为可重建，迁移时可不带。
5. **密钥隔离**：只提交 `.env.example`；`.env` 被 git 忽略；日志不打印 Token。
6. **扩展统一**：Skill 与 MCP 都收敛为 LangChain Tool，Agent 不关心来源。

---

## 6. 文档索引

| 文档 | 内容 |
|---|---|
| `docs/REQUIREMENTS.md` | 行业调研、真实痛点、目标用户、场景、价值主张、需求清单 |
| `docs/FEASIBILITY.md` | 版本兼容矩阵、约束、风险登记、备选方案、Go/No-Go |
| `docs/ACCEPTANCE.md` | 功能范围、14 项可执行验收标准、环境矩阵 |
| `docs/ARCHITECTURE.md` | 架构图、数据流、模块边界、已知限制 |
| `docs/CONFIGURATION.md` | 全部配置项说明与调优建议 |
| `docs/SKILLS.md` | Skill 目录契约、开发示例、命名与排障 |
| `docs/MCP.md` | MCP Server 接入、版本约束与生命周期说明 |
| `docs/MIGRATION.md` | 换电脑/魔搭迁移清单与验收步骤 |
| `docs/TROUBLESHOOTING.md` | 常见错误与修复 |
| `docs/KNOWLEDGE_BASE.md` | 知识库方向、语料结构、元数据与评估方法 |
| `evals/golden_questions.json` | 65 条问答效果测试用例 |
| `evals/evaluate.py` | 生成层评估（答案、来源、拒答、延迟指标） |
| `evals/evaluate_retrieval.py` | 检索层离线评估（hit@k、MRR，不调用大模型） |
| `Redmine.md` | 需求池、里程碑、Issue 看板、风险、变更记录、验收记录 |

---

## 7. 当前状态

- [x] M0 需求分析与技术可行性评估
- [x] M1 脚手架（配置/路径/doctor/bootstrap）
- [x] M2 RAG 核心链路（22 项离线测试全绿）
- [x] M3 LangGraph 单智能体与 CLI
- [x] M4 Skill 与 MCP 扩展
- [x] M5 FastAPI 与 Web 聊天界面
- [ ] M6 文档补齐、离线测试与迁移演练（文档已完成，迁移演练进行中）

详细进度与阻塞项见 `Redmine.md`。
