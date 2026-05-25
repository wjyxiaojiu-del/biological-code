> **中文** | [English](README_zh.md)

# Biological Code

**面向生物科研场景的 AI Agent Workbench**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Biological Code 是一个面向生物科研任务的 AI Agent 工程化项目，支持意图识别、任务拆解、工具调用、RAG 检索、记忆管理与 Agent 评测，帮助科研用户完成文献调研、实验设计和生信分析等高频任务。

---

## Core Features

| 模块 | 能力 | 工程价值 |
|------|------|----------|
| **Intent Router** | 识别用户任务类型（文献/实验/生信/通用） | 任务路由与分发 |
| **ReAct Agent** | Thought / Action / Observation 循环 | Agent 推理与工具调用 |
| **Tool Registry** | `@bio_tool` 装饰器自动注册工具 | JSON Schema 生成、参数校验、调用日志 |
| **三层记忆** | Working / Episodic / Semantic Memory | 会话上下文、历史知识、语义检索 |
| **RAG 检索** | ChromaDB + PubMedBERT 向量检索 | 论文与 Protocol 语义查询 |
| **Agent 评测** | Benchmark Cases + 指标体系 | Intent Acc / Tool Acc / Completion |

---

## Architecture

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

```
Intent Router
    ├── Literature Agent  → 文献检索、论文解析、综述摘要
    │   └── tools: search_pubmed, fetch_abstract, parse_pdf, parse_caj
    ├── Experiment Agent  → 实验方案、Protocol、试剂计算
    │   └── tools: design_primers
    └── Bioinfo Agent     → 序列分析、蛋白检索、通路查询
        └── tools: UniProt, KEGG, AlphaFold, BLAST, Biopython
```

---

## Quick Start

### 安装

```bash
git clone https://github.com/wjyxiaojiu-del/biological-code.git
cd biological-code
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -e ".[dev]"
```

### 配置

工具搜索（PubMed、UniProt、KEGG 等）**不需要 API Key**。

AI 对话功能需要 DeepSeek API Key：

```bash
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY=sk-your-key
```

### 运行

```bash
# 交互式对话
bio chat

# 单次提问
bio ask "帮我找几篇关于 ferroptosis 的最新文献"

# 数据库搜索
bio search "TP53" --source pubmed --limit 5
bio search "TP53" --source uniprot

# 解析论文 PDF
bio pdf paper.pdf

# 环境检查
bio doctor

# Agent 评测
bio eval --verbose
bio eval --category literature
bio eval --output benchmark_results.json
```

---

## Demo 场景

### Demo 1: 文献 Agent

```
You: 帮我找几篇关于 ferroptosis 铁死亡的最新文献，并总结研究方向

→ Intent Router: literature_review
→ Literature Agent: search_pubmed("ferroptosis recent review")
→ 返回论文列表、摘要、关键词
→ 综合总结研究方向
```

### Demo 2: 实验 Agent

```
You: 帮我设计一个 PCR 扩增实验，给出引物设计

→ Intent Router: experiment_design
→ Experiment Agent: design_primers(sequence, product_size_range="150-300")
→ 返回引物对、Tm 值、GC 含量、产物大小
```

### Demo 3: 生信 Agent

```
You: 分析这段 DNA 序列的 ORF：ATGAAATTTGGCCCTATGAAATTT

→ Intent Router: sequence_analysis
→ Bioinfo Agent: find_orfs(sequence)
→ 返回 ORF 位置、长度、蛋白质序列
```

### Demo 4: 综合 Agent

```
You: 我想研究植物干旱胁迫，请帮我找相关文献，并设计初步实验方案

→ Router 拆分为文献检索 + 实验设计
→ Literature Agent 先找文献
→ Experiment Agent 根据文献方向生成实验方案
→ 综合输出研究计划
```

---

## 工具系统

### @bio_tool 装饰器

```python
from biological_code.tools.registry import bio_tool

@bio_tool(
    name="search_pubmed",
    description="Search PubMed for scientific literature",
    agent="literature",  # 工具分类：literature / experiment / bioinfo / general
)
def search_pubmed(query: str, max_results: int = 10) -> dict:
    ...
```

自动能力：
- 从类型注解生成 JSON Schema
- 运行时参数校验（Pydantic）
- 按 agent 分类筛选工具（每个 Agent 只看到相关工具）
- 工具调用日志记录（耗时、成功/失败、参数）
- CLI / Web UI 自动展示工具调用轨迹

### 工具清单

| 工具 | Agent | 功能 |
|------|-------|------|
| `search_pubmed` | literature | PubMed 文献搜索 |
| `fetch_pubmed_abstract` | literature | 获取 PubMed 摘要 |
| `parse_paper_pdf` | literature | PDF 论文解析 |
| `parse_caj_file` | literature | CAJ 文件解析 |
| `search_uniprot` | bioinfo | UniProt 蛋白搜索 |
| `fetch_uniprot_entry` | bioinfo | UniProt 详情 |
| `get_alphafold_structure` | bioinfo | AlphaFold 结构预测 |
| `search_kegg_pathway` | bioinfo | KEGG 通路搜索 |
| `blast_search` | bioinfo | BLAST 序列比对 |
| `find_orfs` | bioinfo | ORF 查找 |
| `translate_dna` | bioinfo | DNA 翻译蛋白 |
| `design_primers` | experiment | PCR 引物设计 |
| `gc_content` | bioinfo | GC 含量计算 |
| `reverse_complement` | bioinfo | 反向互补序列 |

---

## 记忆系统

| 记忆类型 | 存储 | 用途 |
|----------|------|------|
| Working Memory | RAM / deque | 当前对话上下文 |
| Episodic Memory | SQLite | 用户历史任务与会话 |
| Semantic Memory | ChromaDB | 论文、Protocol、领域知识 |

```python
from biological_code.memory.manager import MemoryManager

memory = MemoryManager()
memory.record_user("帮我找 ferroptosis 文献")
memory.record_assistant("找到 5 篇相关论文...")

# 跨记忆检索
results = memory.cross_memory_search("ferroptosis")
# → working: 最近对话
# → episodic: 历史会话
# → semantic: 相关论文
```

---

## Agent 评测

### Benchmark Cases

20 个测试问题，覆盖 4 类场景：

| 类型 | 数量 | 示例 |
|------|------|------|
| 文献检索 | 5 | "帮我找 5 篇 ferroptosis 相关最新论文" |
| 实验设计 | 5 | "设计一个 PCR 扩增实验，并计算引物" |
| 生信分析 | 5 | "分析这段 DNA 序列并翻译成蛋白质" |
| 综合任务 | 5 | "围绕植物干旱胁迫，找文献并设计实验方案" |

### 评测结果

| Test Set | Cases | Intent Accuracy |
|----------|------:|----------------:|
| Literature | 5 | 100% |
| Experiment | 5 | 100% |
| Bioinfo | 5 | 100% |
| Mixed | 5 | 80% |
| **Overall** | **20** | **95%** |

> Mixed 类别中 M1（多步骤文献+实验任务）路由到 Experiment Agent，属于合理偏差。

### 运行评测

```bash
# 运行全部 benchmark
bio eval --verbose

# 按类别运行
bio eval --category literature

# 导出 JSON 报告
bio eval --output benchmark_results.json
```

---

## 项目结构

```
biological-code/
├── src/biological_code/
│   ├── agents/          # Intent Router + ReAct Agent + 专业 Agent
│   ├── tools/           # 工具注册 + 生物工具（NCBI, UniProt, KEGG...）
│   ├── memory/          # 三层记忆系统
│   ├── models/          # DeepSeek 客户端 + Embeddings
│   ├── prompts/         # Prompt 模板 + 缓存
│   ├── evaluation/      # Agent 评测框架
│   └── ui/              # CLI + Gradio Web UI
├── tests/               # 测试套件
├── notebooks/           # Jupyter 教程
└── docs/                # 文档
```

---

## 技术栈

```
Python / DeepSeek / ReAct Agent / ChromaDB / Pydantic / SQLite / Biopython / Pytest
```

---

## Roadmap

- [x] Agent 架构（Intent Router + ReAct Agent + 专业 Agent）
- [x] 工具注册系统（@bio_tool + JSON Schema + 参数校验）
- [x] 工具过滤（每个 Agent 只看到相关类别的工具）
- [x] 生物工具集（PubMed, UniProt, KEGG, AlphaFold, BLAST, BioPython）
- [x] 三层记忆系统（Working / Episodic / Semantic）
- [x] Agent 评测框架（20 Benchmark Cases + 指标体系）
- [x] 工具调用日志（CLI + Web UI 展示每次工具调用详情）
- [x] CLI + Gradio Web UI
- [ ] RAG 知识库管理（上传论文/Protocol 后检索）
- [ ] 多模型适配（DeepSeek / OpenAI / Ollama）
- [ ] AgentFlow 可视化

---

## License

MIT License
