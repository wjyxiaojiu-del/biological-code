> [中文](README_zh.md) | [English](README.md)

# Biological Code

**面向生物科研场景的 AI Agent Workbench**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Biological Code 是一个面向生物科研任务的 AI Agent 工程化项目，支持意图识别、任务拆解、工具调用、RAG 检索、记忆管理与 Agent 评测，帮助科研用户完成文献调研、实验设计和生信分析等高频任务。

---

## 核心功能

| 模块 | 能力 | 工程价值 |
|------|------|----------|
| **意图路由器** | 识别用户任务类型（文献/实验/生信/通用） | 任务路由与分发 |
| **ReAct Agent** | Thought / Action / Observation 循环 | Agent 推理与工具调用 |
| **工具注册中心** | `@bio_tool` 装饰器自动注册工具 | JSON Schema 生成、参数校验、调用日志 |
| **三层记忆** | Working / Episodic / Semantic Memory | 会话上下文、历史知识、语义检索 |
| **RAG 检索** | ChromaDB + PubMedBERT 向量检索 | 论文与 Protocol 语义查询 |
| **Agent 评测** | Benchmark Cases + 指标体系 | Intent Acc / Tool Acc / Completion |

---

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                      User Query                                 │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  Interface Layer    CLI (bio chat/ask) / Gradio Web UI          │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  Intent Router      keyword matching → intent + confidence      │
│  ┌──────────┬──────────────┬──────────────┬──────────────────┐  │
│  │literature│  experiment  │   bioinfo    │     general      │  │
│  └────┬─────┴──────┬───────┴──────┬───────┴────────┬─────────┘  │
└───────┼────────────┼──────────────┼────────────────┼────────────┘
        ▼            ▼              ▼                ▼
┌─────────────────────────────────────────────────────────────────┐
│  Agent Runtime      ReAct Loop (Thought → Action → Observation) │
│  ┌─────────────────┬─────────────────┬────────────────────────┐ │
│  │ LiteratureAgent │ ExperimentAgent │     BioinfoAgent       │ │
│  │ (filtered tools)│ (filtered tools)│    (filtered tools)    │ │
│  └────────┬────────┴────────┬────────┴───────────┬────────────┘ │
└───────────┼─────────────────┼────────────────────┼──────────────┘
            ▼                 ▼                    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Tool Layer         @bio_tool decorator → JSON Schema + Validate │
│  ┌──────────────┬───────────────┬──────────────┬──────────────┐ │
│  │ Literature   │  Experiment   │   Bioinfo    │   General    │ │
│  │ PubMed       │  Primer3      │  UniProt     │  Memory      │ │
│  │ PDF Parser   │  Protocol     │  KEGG        │  Evaluation  │ │
│  │ CAJ Parser   │  Calculator   │  AlphaFold   │              │ │
│  │              │               │  BLAST       │              │ │
│  │              │               │  Biopython   │              │ │
│  └──────────────┴───────────────┴──────────────┴──────────────┘ │
│  + Tool Call Log (latency, success/failure, arguments)          │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  Knowledge & Memory                                             │
│  ┌─────────────────┬─────────────────┬────────────────────────┐ │
│  │ Working Memory  │ Episodic Memory │  Semantic Memory       │ │
│  │ RAM / deque     │ SQLite sessions │  ChromaDB + PubMedBERT │ │
│  │ current context │ history search  │  paper/protocol RAG    │ │
│  └─────────────────┴─────────────────┴────────────────────────┘ │
└──────────────────────────┬──────────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  Final Answer       structured result + citations + tool trace  │
└─────────────────────────────────────────────────────────────────┘
```

### Agent 设计

采用 **ReAct 框架**（Reasoning + Acting），每个 Agent 遵循以下循环：

1. **Thought** — 分析当前状态，决定下一步行动
2. **Action** — 调用工具或查询知识库
3. **Observation** — 接收工具返回结果
4. 重复直到任务完成或达到最大步数

```python
@dataclass
class AgentStep:
    thought: str        # 推理过程
    action: str         # 工具名称
    action_input: dict  # 工具参数
    observation: str    # 工具返回结果
```

### 意图路由

```python
INTENT_KEYWORDS = {
    "literature": ["文献", "论文", "PubMed", "参考文献", "引用"],
    "experiment": ["实验", "Protocol", "引物", "Primer", "Western"],
    "bioinfo": ["序列", "BLAST", "基因", "KEGG", "GO", "通路"],
}
```

路由准确率目标：**≥ 85%**（基于 Benchmark 测试集）

---

## 快速开始

```bash
# 克隆项目
git clone https://github.com/wjyxiaojiu-del/biological-code.git
cd biological-code

# 安装依赖
pip install -r requirements.txt

# 配置 API Key
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY

# 启动 CLI
python -m bio.cli chat

# 启动 Web UI
python -m bio.ui.gradio_app
```

---

## 项目结构

```
biological-code/
├── bio/                    # 核心包
│   ├── cli/                # CLI 入口
│   ├── core/               # 核心引擎
│   │   ├── router.py       # 意图路由
│   │   ├── agent.py        # ReAct Agent
│   │   └── llm.py          # LLM 调用封装
│   ├── tools/              # 工具注册中心
│   │   ├── literature/     # 文献工具（PubMed、PDF、CAJ）
│   │   ├── experiment/     # 实验工具（Primer3、Protocol）
│   │   ├── bioinfo/        # 生信工具（UniProt、KEGG、BLAST）
│   │   └── general/        # 通用工具（记忆、评测）
│   ├── memory/             # 三层记忆系统
│   │   ├── working.py      # 工作记忆（RAM）
│   │   ├── episodic.py     # 情景记忆（SQLite）
│   │   └── semantic.py     # 语义记忆（ChromaDB）
│   ├── rag/                # RAG 检索引擎
│   │   ├── retriever.py    # 检索器
│   │   └── reranker.py     # 重排序
│   └── eval/               # Agent 评测
│       ├── benchmark.py    # 测试用例
│       └── metrics.py      # 评测指标
├── docs/                   # 文档
├── tests/                  # 测试
├── requirements.txt
└── .env.example
```

---

## 内置工具

### 文献类

| 工具 | 功能 | 依赖 |
|------|------|------|
| `pubmed_search` | PubMed 文献检索 | Biopython Entrez |
| `pdf_parse` | PDF 文献解析 | PyMuPDF |
| `caj_parse` | CAJ 文件解析 | 自研解析器 |

### 实验类

| 工具 | 功能 | 依赖 |
|------|------|------|
| `primer_design` | PCR 引物设计 | Primer3-py |
| `protocol_search` | 实验 Protocol 检索 | RAG |
| `reagent_calc` | 试剂浓度计算 | 纯计算 |

### 生信类

| 工具 | 功能 | 依赖 |
|------|------|------|
| `uniprot_query` | 蛋白质数据库查询 | requests |
| `kegg_pathway` | KEGG 通路查询 | requests |
| `blast_search` | 序列比对 | Biopython |
| `alphafold_predict` | 蛋白结构预测 | API |

---

## 评测体系

### 指标定义

| 指标 | 公式 | 目标 |
|------|------|------|
| 意图准确率 | 正确意图数 / 总查询数 | ≥ 85% |
| 工具准确率 | 正确工具调用 / 总工具调用 | ≥ 90% |
| 任务完成率 | 完成任务数 / 总任务数 | ≥ 80% |
| 平均延迟 | 平均响应时间 | ≤ 5s |

### 测试用例

```python
benchmark_cases = [
    {
        "query": "帮我查找关于 CRISPR 在植物中的最新应用",
        "expected_intent": "literature",
        "expected_tools": ["pubmed_search"],
        "expected_output": "应返回5篇以上相关文献"
    },
    {
        "query": "设计一对扩增 ACTIN 基因的引物",
        "expected_intent": "experiment",
        "expected_tools": ["primer_design"],
        "expected_output": "应返回正向和反向引物序列"
    },
]
```

---

## 开发计划

- [x] 意图路由器 + 关键词匹配
- [x] ReAct Agent 核心循环
- [x] 工具注册中心 + 装饰器
- [x] 三层记忆系统
- [x] RAG 检索引擎
- [ ] Gradio Web UI
- [ ] Agent 评测 Dashboard
- [ ] 多轮对话优化
- [ ] 工具链自动编排

---

## 技术栈

| 组件 | 技术 |
|------|------|
| LLM | DeepSeek API |
| Agent 框架 | 自研 ReAct |
| 向量数据库 | ChromaDB |
| Embedding | PubMedBERT |
| Web UI | Gradio |
| 数据库 | SQLite |
| CLI | Click |

---

## 开源许可

MIT License
