# 🧬 Biological Code

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)

**An open-source AI Copilot for biological researchers, powered by DeepSeek-V4-Pro.**

Biological Code connects large language models with professional biological databases (NCBI, UniProt, AlphaFold, KEGG) through an intelligent Agent architecture. It helps researchers design experiments, analyze sequences, and review literature through natural language conversation — no coding required.

> "The most important thing in science is not so much to obtain new facts as to discover new ways of thinking about them." — William Lawrence Bragg

---

## ✨ Features

- 🔬 **Smart Experiment Design** — Describe your goal, get a complete protocol with controls and references
- 🧪 **Bioinformatics Analysis** — Run BLAST, predict structures, design primers via natural language
- 📚 **Literature Review** — Search PubMed, summarize papers, build personal knowledge base
- 📄 **Paper Parser** — Extract structured sections from PDF and CAJ (CNKI) papers
- 🧠 **Persistent Memory** — Remembers your research topics, preferred methods, and experiment history
- ⚡ **DeepSeek-V4-Pro Integration** — 1M context window, native Agent capabilities, adjustable reasoning depth
- 🔒 **Privacy-First** — Vector database and user profiles stay local; only LLM inference uses API
- 💻 **Zero Hardware Requirements** — Runs on any laptop; no GPU needed

---

## 🚀 Quick Start

### 1. Installation

```bash
# Clone the repository
git clone https://github.com/wjyxiaojiu-del/biological-code.git
cd biological-code

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"
```

### 2. Configuration (Optional)

Tools like PubMed search, UniProt, KEGG, BLAST, sequence analysis, and PDF/CAJ parsing work **without any API key**.

For AI chat features (experiment design, literature review, natural language Q&A), add your DeepSeek API key:

```bash
cp .env.example .env
```

Edit `.env`:
```env
DEEPSEEK_API_KEY=sk-your-api-key-here
```

> Get your API key at [https://platform.deepseek.com](https://platform.deepseek.com)

**Optional: NCBI API Key** (raises rate limit from 3 to 10 requests/sec):
```env
NCBI_API_KEY=your-ncbi-key
```
> Get your key at [https://www.ncbi.nlm.nih.gov/account/settings/](https://www.ncbi.nlm.nih.gov/account/settings/)

### 3. Run

**Interactive chat mode:**
```bash
bio chat
```

**Single question mode:**
```bash
bio ask "Design an experiment to validate p53 role in UV-induced DNA damage"
```

**Quick database search:**
```bash
bio search "TP53" --source pubmed --limit 5
bio search "TP53" --source uniprot
bio search "ATGCGACTAGCTAGCTAGCTAGC" --source blast
```

**Check environment health:**
```bash
bio doctor
```

**Demo (no API key needed):**
```bash
# Sequence analysis works offline
bio ask "分析这段DNA序列：ATGAAATTTGGCCCTATGAAATTT"

# See examples/demo_queries.md for more
```

---

## 🏗️ Architecture

```
Interface (CLI / Web / Jupyter)
    ↓
Agent Orchestration (Intent Router → ReAct Loop → Multi-Agent)
    ↓
Tool Layer (NCBI · UniProt · AlphaFold · KEGG · BLAST · BioPython)
    ↓
LLM Engine (DeepSeek-V4-Pro / V4-Flash)
    ↓
Local Infrastructure (PubMedBERT · ChromaDB · Prompt Cache)
```

### Key Design Decisions

| Layer | Technology | Why |
|-------|-----------|-----|
| **LLM** | DeepSeek-V4-Pro | Best open-source Agent capabilities, 1M context, affordable pricing |
| **Embeddings** | PubMedBERT (110M) | Biomedical semantic understanding, CPU-only, ~400MB |
| **Vector DB** | ChromaDB | Pure local SQLite, zero configuration |
| **Agent** | Self-built ReAct | Lightweight, fully controllable, easy to extend |
| **Tools** | `@bio_tool` decorator | Auto-generates JSON Schema, validates parameters with Pydantic |

---

## 📖 Usage Examples

### Experiment Design

```
$ bio chat

You: Design a CRISPR experiment to knock out TP53 in HCT116 cells

🧬 Biological Code
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 Objective
Validate the tumor suppressor function of p53 in HCT116 colorectal
cancer cells through CRISPR-Cas9 mediated knockout.

🧪 Materials
┌─────────────────┬────────────────────────────────┐
│ Cell line       │ HCT116 (wild-type p53)         │
│ gRNA target     │ 5'-GAGTGAGAGGCTGCTGGTGC-3'     │
│ Cas9 format     │ pSpCas9(BB)-2A-Puro            │
│ Transfection    │ Lipofectamine 3000             │
└─────────────────┴────────────────────────────────┘

🔬 Procedure
1. Design and clone gRNA into pSpCas9 vector
2. Transfect HCT116 cells with Cas9-gRNA plasmid
3. Select with puromycin (2 μg/mL, 48h)
4. Isolate single clones by limited dilution
5. Verify knockout by Western Blot and sequencing

📚 References
- PMID: 38123456 — "Optimized CRISPR protocols for HCT116"
- PMID: 37987654 — "p53 knockout validation methods"
```

### Literature Review

```python
from biological_code.agents.router import IntentRouter

router = IntentRouter()
response = router.run(
    "Summarize recent papers on ferroptosis in liver cancer (2025-2026)"
)
print(response)
```

### Sequence Analysis

```
You: Analyze this sequence for ORFs and conserved domains
      ATGCGACTAGCTAGCTAGCTAGCTAGCTAGCTAGCTAGCTAGCTA...

🧬 Biological Code
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔍 Sequence Analysis
- Length: 1,245 bp
- GC Content: 52.3%
- ORFs found: 2
  - ORF1: 345 aa (positions 1-1035)
  - ORF2: 67 aa (positions 892-1092)

🔬 Conserved Domains (InterPro)
- IPR011545: DNA/RNA helicase C-terminal
- IPR014001: Helicase ATP-binding

🧪 Recommended Analysis
- BLAST search against nr database
- AlphaFold structure prediction
- Subcellular localization prediction
```

---

## 🛠️ Development

### Project Structure

```
biological-code/
├── src/biological_code/
│   ├── agents/          # Agent orchestration (Router, ReAct, Experiment)
│   ├── tools/           # Biological tools (NCBI, UniProt, AlphaFold, etc.)
│   ├── memory/          # Working & semantic memory
│   ├── models/          # LLM clients (DeepSeek) + embeddings
│   ├── prompts/         # System prompt templates + caching
│   └── ui/              # CLI (Rich) and Web (Gradio)
├── tests/               # pytest suite
├── notebooks/           # Tutorial Jupyter notebooks
└── docs/                # Documentation
```

### Running Tests

```bash
# Quick unit tests
pytest tests/unit -v

# Including slow integration tests (requires network)
pytest -v --runslow

# With coverage
pytest --cov=biological_code --cov-report=html
```

### Adding a New Tool

```python
from biological_code.tools.registry import bio_tool

@bio_tool(
    name="my_tool",
    description="What this tool does"
)
def my_tool(param1: str, param2: int = 10) -> dict:
    """Implementation here."""
    return {"result": "success"}
```

The `@bio_tool` decorator automatically:
- Registers the function in the global registry
- Generates OpenAI-compatible JSON Schema from type hints
- Validates parameters using Pydantic at runtime
- Makes it available to the Agent for tool calling

---

## 💰 Cost Analysis

Biological Code uses a **hybrid cloud-local architecture** to minimize costs:

| Component | Cost | Notes |
|-----------|------|-------|
| DeepSeek-V4-Pro | ¥12/MT input, ¥24/MT output | Complex tasks only |
| DeepSeek-V4-Flash | ¥1/MT input, ¥2/MT output | Default for simple queries |
| PubMedBERT | Free | Local CPU inference |
| ChromaDB | Free | Local SQLite storage |
| Bio databases | Free | NCBI, UniProt, AlphaFold, KEGG, BLAST |
| NCBI API Key | Free | Optional, raises rate limit 3→10 req/s |

**Estimated monthly cost for a graduate student:** ¥50–120

---

## 🗺️ Roadmap

- [x] Project scaffold and core architecture
- [x] DeepSeek-V4-Pro API integration
- [x] Tool registration framework with 24 biological tools
- [x] ReAct Agent loop with function calling
- [x] Rich CLI interface
- [x] Gradio Web UI
- [x] Paper PDF/CAJ parsing and section extraction
- [x] NCBL BLAST sequence alignment
- [x] NCBI API key support for higher rate limits
- [ ] Jupyter Magic extension (`%bio`)
- [ ] Local lightweight model support (Qwen2.5-7B)
- [ ] Multi-agent collaboration for complex projects
- [ ] Plugin system for custom tools

---

## 🤝 Contributing

Contributions are welcome! Please see our [Contributing Guide](docs/contributing.md) for details.

**Areas we need help:**
- Adding more biological databases (Ensembl, PDB, STRING)
- Improving prompt templates for specific subfields (immunology, neuroscience, plant biology)
- Building tutorial notebooks
- Testing with real biological use cases

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

## 🙏 Acknowledgments

- [DeepSeek](https://deepseek.com) for the powerful V4 series models
- [NCBI](https://ncbi.nlm.nih.gov), [UniProt](https://uniprot.org), [EBI](https://ebi.ac.uk) for open biological data
- [BioPython](https://biopython.org) community for foundational bioinformatics tools

---

<div align="center">

**[⬆ Back to Top](#-biological-code)**

Made with ❤️ for the biological research community

</div>
