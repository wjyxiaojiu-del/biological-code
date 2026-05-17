# Biological Code Architecture

## Overview

Biological Code follows a **layered architecture** with clear separation of concerns:

1. **Interface Layer** — How users interact (CLI, Web, Jupyter)
2. **Agent Layer** — Intent recognition and task orchestration
3. **Tool Layer** — Biological database integrations
4. **Model Layer** — LLM and embedding model clients
5. **Infrastructure Layer** — Local storage, caching, and memory

## Agent Design

### ReAct Loop

The core Agent implements the ReAct (Reasoning + Acting) pattern:

```
User Query → Intent Router → ReAct Agent
    ↓
Thought: What do I need to know?
    ↓
Action: Call Tool (e.g., search_pubmed)
    ↓
Observation: Tool returns data
    ↓
[Repeat until sufficient information]
    ↓
Final Answer
```

### Multi-Agent Routing

For complex tasks, the Intent Router dispatches to specialized agents:

- `ExperimentAgent` — Protocol design with safety checks
- `LiteratureAgent` — Paper analysis and synthesis
- `BioinfoAgent` — Sequence and structure analysis

## Tool System

Tools are registered via the `@bio_tool` decorator which:

1. Inspects function signature and type hints
2. Generates a Pydantic model for validation
3. Creates OpenAI-compatible JSON Schema
4. Registers in the global ToolRegistry

This allows the LLM to discover and call tools dynamically.

## Memory Architecture

### Three-Level Memory

| Level | Scope | Storage | Latency |
|-------|-------|---------|---------|
| Working Memory | Current session | Python deque (RAM) | <1ms |
| Episodic Memory | Session history | SQLite (local disk) | ~10ms |
| Semantic Memory | Papers/knowledge | ChromaDB (local) | ~50ms |

### Vector Search

Papers are embedded using **PubMedBERT** (768-dim) and stored in ChromaDB with cosine similarity. This enables semantic search across the user's personal literature collection.

## Prompt Engineering

### System Prompt Templates

Jinja2 templates in `prompts/system/` define agent behavior:

- `experiment.j2` — Protocol design guidelines and safety rules
- `literature.j2` — Citation standards and synthesis methods

### Prompt Cache

Compiled prompts are cached by a hash of (template_name + tools_hash + context). This reduces repeated compilation overhead by ~90% for recurring tasks.

## Security & Ethics

- All user data (papers, experiment records) stays local
- API keys are read from environment variables, never hardcoded
- Experiment designs include safety warnings and PI approval reminders
- No medical diagnostic advice is provided
