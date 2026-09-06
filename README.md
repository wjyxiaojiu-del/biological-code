# Horticulture Code

**面向园艺科研（蔬菜/水果/花卉）的 AI 研究助手** 

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Horticulture Code 是一个面向蔬菜、水果、花卉等园艺作物科研场景的 AI Agent 工具，帮助研究人员完成文献调研、序列分析、实验方案设计等日常科研任务。

---

## 使用场景

- 文献检索与自动总结（PubMed / 知网）
- DNA/RNA/蛋白质序列分析（ORF 查找、翻译、GC 含量、BLAST 比对）
- PDF / CAJ 文献智能解析（支持中英文）
- 实验流程参考（PCR 引物设计、酶切方案）

## 技术架构

| 模块 | 说明 |
|------|------|
| **ReAct Agent** | Thought → Action → Observation 推理循环，可调用工具完成多步骤任务 |
| **工具注册系统** | `@hort_tool` 装饰器自动生成参数校验与 JSON Schema |
| **会话记忆** | 支持对话上下文管理与长时记忆存储 |
| **Web 界面** | 基于 Next.js + FastAPI，响应式设计 |

## 快速开始

```bash
# 安装
pip install -e .

# 配置 API Key
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY

# 启动后端
uvicorn biological_code.api.main:app --reload

# 启动前端
cd frontend && npm install && npm run dev
```

## 项目结构

```
src/biological_code/
  ├── agent.py          # ReAct Agent
  ├── router.py         # 意图识别
  ├── tools/            # 文献/序列/解析工具
  ├── models/           # LLM 客户端
  ├── memory/           # 会话记忆
  └── api/              # FastAPI 后端
frontend/               # Next.js 前端
```

## License

MIT
