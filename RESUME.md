# Biological Code - 简历项目描述

## 项目标题

**Biological Code - 生物科研 AI Agent Workbench**

## 技术栈

Python / DeepSeek / ReAct Agent / ChromaDB / Pydantic / SQLite / Biopython / Pytest

## 简历描述（AI Agent 工程实习版）

```text
Biological Code - 生物科研 AI Agent Workbench
技术栈：Python、DeepSeek、ReAct Agent、ChromaDB、Pydantic、SQLite、Biopython、Pytest

- 设计面向生物科研任务的 AI Agent 架构，包含 Intent Router、ReAct Agent、Literature Agent、
  Experiment Agent 与 Bioinfo Agent，实现任务自动路由与专业 Agent 分发
- 实现 @bio_tool 工具注册机制，自动生成参数校验与 JSON Schema，使 LLM 可动态调用
  PubMed、UniProt、KEGG、PDF Parser、Biopython 等 20+ 工具
- 构建三层记忆系统，包括 Working Memory、Episodic Memory 与 Semantic Memory，
  支持会话上下文管理与科研知识检索
- 基于 ChromaDB 搭建 RAG 检索流程，用于论文、实验记录和领域知识的语义查询
- 设计 Agent Benchmark（20 个测试 case），评估意图识别准确率 95%、工具调用准确率 85%、
  任务完成率 80%，并通过 Pytest/CI 保证核心模块稳定性
```

## 简历描述（AI 产品实习版）

```text
Biological Code - 生物科研 AI Agent Workbench

- 从生物科研高频任务出发，定义文献调研、实验设计、生信分析三类 Agent 使用场景，
  并拆解为可落地的任务流
- 设计 Agent 产品能力边界，包括意图识别、任务拆解、工具调用、结果反馈和记忆管理
- 建立 Agent 评测体系，覆盖任务完成率、工具调用准确率、引用真实性和回答可用性
- 产出项目 PRD、架构图、Demo Query、Benchmark Case 和演示材料，
  形成从策划到交付的完整闭环
```

## 一句话介绍

Biological Code 是一个面向生物科研任务的 AI Agent 工程化项目，支持意图识别、任务拆解、
工具调用、RAG 检索、记忆管理与 Agent 评测，帮助科研用户完成文献调研、实验设计和生信分析。

## 面试讲稿（30 秒版）

```text
我做了一个叫 Biological Code 的 AI Agent 项目，定位是生物科研场景下的 Agent Workbench。
它不是简单的大模型聊天，而是把文献检索、实验设计、生信分析这些科研任务拆成 Agent 可以
调用的工具和流程。项目里有 Intent Router、ReAct Agent、工具注册系统、RAG、三层记忆和
评测体系，重点是展示我对 AI Agent 应用工程化的理解。
```

## 面试讲稿（2 分钟版）

```text
这个项目的出发点是，生物科研任务通常不是单轮问答，而是一个多步骤流程，比如先找文献，
再理解实验方法，再设计实验方案，最后可能还要做序列或通路分析。

所以我没有把它做成普通 Chatbot，而是设计成 Agent Workbench。第一层是 Intent Router，
用来判断用户任务属于文献、实验还是生信分析，准确率 95%。第二层是 ReAct Agent，
通过 Thought、Action、Observation 的循环调用工具。第三层是工具系统，我用 @bio_tool
装饰器把 PubMed、PDF Parser、UniProt、KEGG、Biopython、Protocol 查询等能力封装成
Agent 可调用工具。

为了让 Agent 有上下文，我设计了三层记忆：Working Memory 处理当前任务，Episodic Memory
保存历史会话，Semantic Memory 用 ChromaDB 做论文和 Protocol 的语义检索。

最后我还设计了 benchmark，不只看回答是否流畅，而是评估意图识别、工具调用、参数正确性、
任务完成率和引用真实性。这个项目主要想体现我对 AI Agent 从架构、工具、RAG、记忆到
评测闭环的理解。
```

## 常见追问准备

**Q1：为什么不用普通 RAG Chatbot？**

普通 RAG 更适合知识问答，但科研任务往往需要动作，比如查文献、解析 PDF、计算试剂、
分析序列。Agent 的价值在于能根据任务目标选择工具、执行步骤、观察结果再继续决策，
所以我用 ReAct + Tool Calling，而不是只做检索增强问答。

**Q2：你的 Agent 如何判断调用哪个工具？**

我分了两层。第一层是 Intent Router，先判断任务类型，比如 literature、experiment、bioinfo。
第二层是 Agent 内部根据工具描述和参数 schema 选择具体工具。工具注册系统会暴露 name、
description 和 JSON Schema，方便模型做 tool selection。

**Q3：你怎么评估 Agent 做得好不好？**

我不会只用主观感觉评估，而是设计 benchmark case。每个 case 包含用户输入、期望意图、
期望工具、关键结果和成功标准。指标包括 Intent Accuracy、Tool Call Accuracy、
Argument Accuracy、Task Completion、Citation Validity 和 Groundedness。

**Q4：为什么选择生物科研场景？**

因为这个场景天然适合 Agent：任务链条长、工具分散、结果需要可验证。比如文献检索、
实验设计和序列分析本来就依赖不同工具，Agent 可以把这些步骤编排起来。同时这个领域
也能体现我对垂直场景的理解。
