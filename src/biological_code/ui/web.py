"""Gradio Web UI for Biological Code — Professional Edition."""

import os
from typing import Generator

import gradio as gr

from biological_code.agents.router import IntentRouter
from biological_code.memory.manager import MemoryManager
from biological_code.tools.registry import get_call_log
from biological_code.tools.ncbi import search_pubmed, fetch_pubmed_abstract
from biological_code.tools.uniprot import search_uniprot
from biological_code.tools.alphafold import get_alphafold_structure
from biological_code.tools.kegg import search_kegg_pathway
from biological_code.tools.blast import blast_search
from biological_code.tools.local.biopython_tools import parse_fasta, design_primers
from biological_code.tools.pdf_parser import parse_paper_pdf
from biological_code.tools.caj_parser import parse_caj_file

router = None
memory_manager = None


def get_router() -> IntentRouter:
    """Lazy-init the intent router."""
    global router
    if router is None:
        router = IntentRouter()
    return router


def get_memory() -> MemoryManager:
    """Lazy-init the memory manager."""
    global memory_manager
    if memory_manager is None:
        memory_manager = MemoryManager(session_id="web-session")
    return memory_manager


def _format_tool_log() -> str:
    """Format tool call log as markdown for display in chat."""
    call_log = get_call_log()
    records = call_log.to_dicts()
    if not records:
        return ""

    lines = ["\n\n---\n### Tool Call Log\n"]
    lines.append("| # | Tool | Status | Latency |")
    lines.append("|---|------|--------|--------|")
    for i, r in enumerate(records, 1):
        status = "OK" if r["success"] else "FAIL"
        lines.append(f"| {i} | `{r['tool']}` | {status} | {r['latency_ms']:.0f}ms |")

    summary = call_log.summary()
    lines.append(
        f"\n*{summary['total_calls']} calls, "
        f"{summary['success_count']} succeeded, "
        f"avg {summary['avg_latency_ms']:.0f}ms*"
    )
    return "\n".join(lines)


def chat_respond(message: str, history: list[list[str]]) -> Generator[str, None, None]:
    """Handle chat message with memory context."""
    if not message.strip():
        yield ""
        return

    try:
        mem = get_memory()
        r = get_router()

        mem.record_user(message)
        memory_context = _build_memory_context(mem, message)

        response = r.run(message, memory_context=memory_context)

        mem.record_assistant(response)
        mem.auto_summarize_if_needed()

        tool_log = _format_tool_log()
        if tool_log:
            response = response + tool_log

        yield response
    except Exception as e:
        yield f"Error: {e}"


def _build_memory_context(mem: MemoryManager, query: str) -> str | None:
    """Build context string from memory search results."""
    results = mem.cross_memory_search(query)
    parts = []

    episodic_hits = results.get("episodic", [])
    if episodic_hits:
        past = "\n".join(
            f"  - [{h.get('role', '?')}] {h.get('content', '')[:150]}"
            for h in episodic_hits[:2]
        )
        parts.append(f"Relevant past conversations:\n{past}")

    semantic_hits = results.get("semantic", [])
    if semantic_hits:
        papers = "\n".join(
            f"  - {h.get('metadata', {}).get('title', 'Untitled')}"
            for h in semantic_hits[:2]
        )
        parts.append(f"Related papers:\n{papers}")

    return "\n\n".join(parts) if parts else None


def search_database(query: str, source: str, max_results: int) -> str:
    """Search biological databases and return results."""
    if not query.strip():
        return "Please enter a search query."

    try:
        if source == "PubMed":
            result = search_pubmed(query, max_results)
            articles = result.get("articles", [])
            if not articles:
                return "No results found."

            md = f"### Found {result.get('total_count', 0)} results\n\n"
            for a in articles:
                md += (
                    f"**{a.get('title', 'N/A')}**\n"
                    f"- PMID: `{a.get('pmid', 'N/A')}` | "
                    f"Journal: {a.get('journal', 'N/A')} ({a.get('pub_date', 'N/A')})\n"
                    f"- Authors: {', '.join(a.get('authors', []))}\n\n"
                )
            return md

        elif source == "UniProt":
            result = search_uniprot(query, max_results=max_results)
            proteins = result.get("proteins", [])
            if not proteins:
                return "No results found."

            md = f"### Found {result.get('total', 0)} proteins\n\n"
            for p in proteins:
                md += (
                    f"**{p.get('protein_name', 'N/A')}**\n"
                    f"- Accession: `{p.get('accession', 'N/A')}` | "
                    f"Length: {p.get('length', 0)} aa\n"
                    f"- Genes: {', '.join(p.get('gene_names', []))} | "
                    f"Organism: {p.get('organism', 'N/A')}\n\n"
                )
            return md

        elif source == "KEGG":
            result = search_kegg_pathway(query)
            pathways = result.get("pathways", [])
            if not pathways:
                return "No results found."

            md = f"### Found {result.get('total', 0)} pathways\n\n"
            for p in pathways:
                md += (
                    f"**{p.get('name', 'N/A')}**\n"
                    f"- ID: `{p.get('pathway_id', 'N/A')}` | "
                    f"[View on KEGG]({p.get('url', '')})\n\n"
                )
            return md

        elif source == "BLAST":
            result = blast_search(query, max_targets=max_results)
            hits = result.get("hits", [])
            if not hits:
                return "No BLAST hits found."

            md = f"### BLAST Results ({result.get('hits_found', 0)} hits)\n\n"
            md += f"Query: `{result.get('query_id', '')}` | "
            md += f"Length: {result.get('query_length', 0)} bp\n\n"
            for h in hits:
                md += (
                    f"**{h.get('title', 'N/A')[:100]}**\n"
                    f"- Accession: `{h.get('accession', 'N/A')}` | "
                    f"E-value: {h.get('evalue', 'N/A')} | "
                    f"Identity: {h.get('identity', 0)}%\n\n"
                )
            return md

        else:
            return f"Unknown source: {source}"

    except Exception as e:
        return f"Search failed: {e}"


def get_paper_detail(pmid: str) -> str:
    """Fetch and display a paper's abstract."""
    if not pmid.strip():
        return "Please enter a PMID."

    try:
        result = fetch_pubmed_abstract(pmid.strip())
        if "error" in result:
            return f"Error: {result['error']}"

        md = f"## {result.get('title', 'N/A')}\n\n"
        md += f"**PMID:** `{result.get('pmid', 'N/A')}` | "
        md += f"**Journal:** {result.get('journal', 'N/A')} ({result.get('year', 'N/A')})\n\n"
        md += f"**Authors:** {', '.join(result.get('authors', []))}\n\n"
        if result.get("doi"):
            md += f"**DOI:** `{result['doi']}`\n"
        if result.get("keywords"):
            md += f"**Keywords:** {', '.join(result['keywords'])}\n"
        md += f"\n### Abstract\n\n{result.get('abstract', 'No abstract available.')}"
        return md

    except Exception as e:
        return f"Failed to fetch paper: {e}"


def analyze_sequence(sequence: str) -> str:
    """Analyze a DNA/RNA sequence."""
    if not sequence.strip():
        return "Please enter a sequence."

    try:
        result = parse_fasta(sequence)
        md = "### Sequence Statistics\n\n"
        md += "| Property | Value |\n|:---|:---|\n"
        md += f"| Header | {result.get('header', 'unnamed')} |\n"
        md += f"| Length | **{result.get('length', 0)}** bp |\n"
        md += f"| GC Content | **{result.get('gc_content', 0)}%** |\n"
        md += f"| A | {result.get('a_count', 0)} |\n"
        md += f"| T | {result.get('t_count', 0)} |\n"
        md += f"| G | {result.get('g_count', 0)} |\n"
        md += f"| C | {result.get('c_count', 0)} |\n"
        return md

    except Exception as e:
        return f"Analysis failed: {e}"


def run_blast(sequence: str, program: str, database: str, max_hits: int) -> str:
    """Run BLAST search."""
    if not sequence.strip():
        return "Please enter a DNA or protein sequence."

    try:
        result = blast_search(
            sequence=sequence,
            program=program,
            database=database,
            max_targets=int(max_hits),
        )
        hits = result.get("hits", [])
        if not hits:
            return "No BLAST hits found. Try adjusting parameters."

        md = f"### BLAST Results\n\n"
        md += f"| Query | Program | Database | Hits |\n"
        md += f"|:---|:---|:---|:---|\n"
        md += (
            f"| `{result.get('query_id', '')}` | {result.get('program', '')} "
            f"| {result.get('database', '')} | {result.get('hits_found', 0)} |\n\n"
        )

        md += "| # | Accession | Title | E-value | Identity |\n"
        md += "|:---|:---|:---|:---|:---|\n"
        for i, h in enumerate(hits[:15], 1):
            title_short = h.get("title", "N/A")[:80]
            md += (
                f"| {i} | `{h.get('accession', 'N/A')}` "
                f"| {title_short} "
                f"| {h.get('evalue', 'N/A')} "
                f"| {h.get('identity', 0)}% |\n"
            )
        return md

    except Exception as e:
        return f"BLAST failed: {e}"


def parse_uploaded_paper(file_path) -> str:
    """Parse an uploaded PDF or CAJ paper."""
    if not file_path:
        return "Please upload a PDF or CAJ file."

    if hasattr(file_path, "name"):
        file_path = file_path.name

    suffix = os.path.splitext(file_path)[1].lower()

    try:
        if suffix == ".caj":
            result = parse_caj_file(file_path)
        else:
            result = parse_paper_pdf(file_path)
    except Exception as e:
        return f"Failed to parse file: {e}"

    if "error" in result:
        return f"Error: {result['error']}"

    md = f"## {result.get('title', 'Unknown Title')}\n\n"

    meta_parts = []
    if result.get("author"):
        meta_parts.append(f"**Author:** {result['author']}")
    if result.get("doi"):
        meta_parts.append(f"**DOI:** `{result['doi']}`")
    if result.get("pmid"):
        meta_parts.append(f"**PMID:** `{result['pmid']}`")
    if result.get("extraction_method"):
        meta_parts.append(f"**Method:** {result['extraction_method']}")
    if meta_parts:
        md += " | ".join(meta_parts) + "\n\n"

    if result.get("keywords"):
        md += f"**Keywords:** {', '.join(result['keywords'])}\n\n"

    md += (
        f"**Pages:** {result.get('page_count', 0)} | "
        f"**Sections:** {', '.join(result.get('sections_found', []))}\n\n---\n\n"
    )

    for section, title in [
        ("abstract", "Abstract"),
        ("introduction", "Introduction"),
        ("methods", "Methods"),
        ("results", "Results"),
        ("discussion", "Discussion"),
        ("conclusion", "Conclusion"),
    ]:
        content = result.get(section, "")
        if content:
            md += f"### {title}\n\n{content[:2500]}\n\n---\n\n"

    refs = result.get("references", [])
    if refs:
        md += f"### References ({len(refs)})\n\n"
        for ref in refs[:15]:
            md += f"- [{ref.get('number', '?')}] {ref.get('text', '')[:200]}\n"
        if len(refs) > 15:
            md += f"- *... and {len(refs) - 15} more*\n"
    elif result.get("references_preview"):
        md += f"### References (preview)\n\n{result['references_preview'][:1000]}\n"

    return md


# ═══════════════════════════════════════════════════════════════════════════════
#  CUSTOM CSS — Injected via <style> tag (Gradio 6.x Shadow DOM workaround)
# ═══════════════════════════════════════════════════════════════════════════════

CUSTOM_CSS = """
/* ══ Global ══ */
.gradio-container {
    max-width: 1400px !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans SC', sans-serif !important;
    background: #f8fafc !important;
    padding: 12px !important;
}

/* ══ Animated Gradient Header ══ */
.bc-header {
    position: relative;
    text-align: center;
    padding: 44px 28px 36px;
    margin-bottom: 8px;
    background: linear-gradient(135deg, #0c4a6e 0%, #075985 25%, #0e7490 50%, #0891b2 75%, #22d3ee 100%);
    background-size: 400% 400%;
    border-radius: 20px;
    color: white;
    overflow: hidden;
    animation: gradientShift 12s ease infinite;
    box-shadow: 0 8px 32px rgba(8, 145, 178, 0.25);
}
@keyframes gradientShift {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
.bc-header::before {
    content: '';
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at 20% 80%, rgba(34, 211, 238, 0.15) 0%, transparent 50%),
                radial-gradient(circle at 80% 20%, rgba(255, 255, 255, 0.08) 0%, transparent 40%);
    pointer-events: none;
}
.bc-header-content { position: relative; z-index: 1; }
.bc-header h1 {
    font-size: 2.6em; font-weight: 800; margin: 0;
    letter-spacing: -1px;
    text-shadow: 0 2px 12px rgba(0,0,0,0.2);
    color: white !important;
}
.bc-header .subtitle {
    font-size: 1.15em; opacity: 0.88; margin-top: 8px;
    font-weight: 400; letter-spacing: 0.3px;
    color: white !important;
}
.bc-header .tagline {
    font-size: 0.85em; opacity: 0.65; margin-top: 12px;
    font-style: italic; max-width: 600px;
    margin-left: auto; margin-right: auto; line-height: 1.5;
    color: rgba(255,255,255,0.85) !important;
}
.bc-badges {
    display: flex; justify-content: center; gap: 10px;
    margin-top: 18px; flex-wrap: wrap;
}
.bc-badges span {
    background: rgba(255,255,255,0.12);
    backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
    padding: 5px 16px; border-radius: 24px;
    font-size: 0.78em; font-weight: 500;
    border: 1px solid rgba(255,255,255,0.15);
    transition: all 0.25s ease;
    color: white !important;
}
.bc-badges span:hover {
    background: rgba(255,255,255,0.22);
    transform: translateY(-2px);
}

/* ══ Footer ══ */
.bc-footer {
    text-align: center; padding: 24px 16px;
    color: #94a3b8; font-size: 0.82em;
    margin-top: 32px; border-top: 1px solid #e2e8f0;
    background: white; border-radius: 16px;
}
.bc-footer a { color: #0891b2; text-decoration: none; font-weight: 500; }
.bc-footer a:hover { color: #0e7490; text-decoration: underline; }

/* ══ Markdown output (rendered in Light DOM) ══ */
.md-output { line-height: 1.75 !important; font-size: 0.95em !important; }
.md-output h2 {
    color: #0c4a6e !important; border-bottom: 2px solid #e0f2fe;
    padding-bottom: 10px; margin-top: 24px !important;
    font-weight: 700 !important; font-size: 1.3em !important;
}
.md-output h3 {
    color: #115e59 !important; margin-top: 20px !important;
    font-weight: 600 !important; font-size: 1.1em !important;
}
.md-output code {
    background: #f0fdfa !important; color: #0e7490 !important;
    padding: 3px 8px !important; border-radius: 6px !important;
    font-size: 0.88em !important;
    font-family: 'JetBrains Mono', 'Fira Code', monospace !important;
    border: 1px solid #ccfbf1 !important;
}
.md-output pre code {
    display: block; padding: 16px !important;
    overflow-x: auto; border-radius: 10px !important;
}
.md-output table {
    border-radius: 10px; overflow: hidden;
    border-collapse: separate; border-spacing: 0;
    width: 100%; margin: 16px 0;
    box-shadow: 0 1px 3px rgba(0,0,0,0.05);
}
.md-output th {
    background: #f0fdfa !important; color: #0e7490 !important;
    font-weight: 600 !important; padding: 10px 14px !important;
    text-align: left; border-bottom: 2px solid #ccfbf1;
}
.md-output td {
    padding: 10px 14px !important; border-bottom: 1px solid #f1f5f9;
}
.md-output tr:last-child td { border-bottom: none; }
.md-output tr:hover td { background: #f8fafc; }
.md-output a {
    color: #0891b2 !important; text-decoration: none !important;
    border-bottom: 1px solid transparent; transition: border-color 0.2s;
}
.md-output a:hover { border-bottom-color: #0891b2; }
.md-output blockquote {
    border-left: 4px solid #0891b2 !important; background: #f0f9ff !important;
    padding: 12px 16px !important; border-radius: 0 8px 8px 0 !important;
    color: #0c4a6e !important; margin: 12px 0 !important;
}
.md-output hr { border: none; border-top: 1px solid #e2e8f0; margin: 20px 0; }

/* ══ Scrollbar ══ */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #94a3b8; }

/* ══ Responsive ══ */
@media (max-width: 768px) {
    .bc-header h1 { font-size: 1.8em; }
    .bc-header .subtitle { font-size: 1em; }
    .bc-badges { gap: 6px; }
    .bc-badges span { font-size: 0.7em; padding: 4px 10px; }
}
"""


# ═══════════════════════════════════════════════════════════════════════════════
#  THEME — Covers Shadow DOM components that CSS cannot reach
# ═══════════════════════════════════════════════════════════════════════════════

_THEME = gr.themes.Soft(
    primary_hue="cyan",
    secondary_hue="teal",
    neutral_hue="slate",
    font=gr.themes.GoogleFont("Inter"),
)


_THEME = gr.themes.Soft(
    primary_hue="cyan",
    secondary_hue="teal",
    neutral_hue="slate",
    font=gr.themes.GoogleFont("Inter"),
)


# ═══════════════════════════════════════════════════════════════════════════════
#  UI BUILDER
# ═══════════════════════════════════════════════════════════════════════════════

def build_ui() -> gr.Blocks:
    """Build the professional Gradio interface."""
    with gr.Blocks(title="Biological Code", analytics_enabled=False) as demo:

        # ── Inject CSS via HTML (Gradio 6.x Shadow DOM workaround) ──
        gr.HTML(f"<style>{CUSTOM_CSS}</style>")

        # ── Animated Header ──
        gr.HTML("""
        <div class="bc-header">
            <div class="bc-header-content">
                <h1>Biological Code</h1>
                <p class="subtitle">AI Copilot for Biological Researchers</p>
                <p class="tagline">
                    "The most important thing in science is not so much to obtain new facts
                    as to discover new ways of thinking about them."
                </p>
                <div class="bc-badges">
                    <span>NCBI PubMed</span>
                    <span>UniProt</span>
                    <span>AlphaFold</span>
                    <span>KEGG</span>
                    <span>BLAST</span>
                    <span>BioPython</span>
                    <span>DeepSeek V4</span>
                </div>
            </div>
        </div>
        """)

        # ── Tabbed Navigation ──
        with gr.Tabs():

            # ═══════════════ Tab 1: AI Chat ═══════════════
            with gr.Tab("AI Chat", id="chat"):
                gr.Markdown(
                    "Ask anything about biology — experiment design, literature review, "
                    "sequence analysis, pathway exploration. The AI remembers your research context.",
                )
                gr.ChatInterface(
                    fn=chat_respond,
                    examples=[
                        "设计一个CRISPR敲除TP53的实验方案",
                        "Summarize recent papers on ferroptosis in liver cancer (2025-2026)",
                        "BRCA1蛋白的AlphaFold结构是怎样的？",
                        "查找KEGG中与细胞凋亡相关的通路",
                        "分析序列: ATGAAATTTGGCCCTATGAAATTTGGCCC",
                    ],
                    cache_examples=False,
                )

            # ═══════════════ Tab 2: Database Search ═══════════════
            with gr.Tab("Database Search", id="search"):
                with gr.Row(equal_height=False):
                    # Left: Parameters Panel
                    with gr.Column(scale=1, min_width=320):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>🔍</span>Search Parameters</div>")
                            search_query = gr.Textbox(
                                label="Query",
                                placeholder="e.g., TP53, CRISPR, apoptosis, ATGCGACTAGC...",
                                lines=1,
                                elem_classes=["bc-input"],
                            )
                            search_source = gr.Radio(
                                choices=["PubMed", "UniProt", "KEGG", "BLAST"],
                                value="PubMed",
                                label="Database",
                            )
                            search_limit = gr.Slider(
                                minimum=1, maximum=20, value=5, step=1,
                                label="Max Results",
                            )
                            search_btn = gr.Button(
                                "🔍  Search Database",
                                variant="primary",
                            )
                            gr.Markdown(
                                "*Tip: Find PMIDs at [pubmed.ncbi.nlm.nih.gov](https://pubmed.ncbi.nlm.nih.gov)*",
                                elem_classes=["md-output"],
                            )

                    # Right: Results Panel
                    with gr.Column(scale=2):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>📋</span>Results</div>")
                            search_results = gr.Markdown(
                                label="Results",
                                elem_classes=["md-output"],
                            )

                search_btn.click(
                    fn=search_database,
                    inputs=[search_query, search_source, search_limit],
                    outputs=[search_results],
                )
                search_query.submit(
                    fn=search_database,
                    inputs=[search_query, search_source, search_limit],
                    outputs=[search_results],
                )

            # ═══════════════ Tab 3: Paper Reader ═══════════════
            with gr.Tab("Paper Reader", id="paper"):
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1, min_width=320):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>📄</span>PubMed Lookup</div>")
                            pmid_input = gr.Textbox(
                                label="PubMed ID (PMID)",
                                placeholder="e.g., 38123456",
                            )
                            fetch_btn = gr.Button(
                                "📥  Fetch Paper",
                                variant="primary",
                            )
                            gr.Markdown(
                                "*Enter a PMID to retrieve title, abstract, authors and metadata.*",
                                elem_classes=["md-output"],
                            )

                    with gr.Column(scale=2):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>📖</span>Paper Details</div>")
                            paper_display = gr.Markdown(
                                elem_classes=["md-output"],
                            )

                fetch_btn.click(
                    fn=get_paper_detail,
                    inputs=[pmid_input],
                    outputs=[paper_display],
                )
                pmid_input.submit(
                    fn=get_paper_detail,
                    inputs=[pmid_input],
                    outputs=[paper_display],
                )

            # ═══════════════ Tab 4: Sequence Analysis ═══════════════
            with gr.Tab("Sequence Analysis", id="seq"):
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>🧬</span>Input Sequence</div>")
                            seq_input = gr.Textbox(
                                label="DNA / RNA Sequence",
                                placeholder="Paste FASTA or raw sequence...\n>example\nATGCGACTAGCTAGCTAGCTAGC",
                                lines=10,
                            )
                            analyze_btn = gr.Button(
                                "🔬  Analyze Sequence",
                                variant="primary",
                            )

                    with gr.Column(scale=2):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>📊</span>Analysis Results</div>")
                            seq_results = gr.Markdown(
                                elem_classes=["md-output"],
                            )

                analyze_btn.click(
                    fn=analyze_sequence,
                    inputs=[seq_input],
                    outputs=[seq_results],
                )

            # ═══════════════ Tab 5: BLAST Search ═══════════════
            with gr.Tab("BLAST Search", id="blast"):
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1, min_width=320):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>🚀</span>BLAST Parameters</div>")
                            blast_seq = gr.Textbox(
                                label="Query Sequence",
                                placeholder="Paste DNA or protein sequence (FASTA or raw)...",
                                lines=8,
                            )
                            with gr.Row():
                                blast_program = gr.Radio(
                                    choices=["blastn", "blastp"],
                                    value="blastn",
                                    label="Program",
                                )
                                blast_db = gr.Dropdown(
                                    choices=["nt", "nr", "refseq_rna", "refseq_protein"],
                                    value="nt",
                                    label="Database",
                                )
                            blast_hits = gr.Slider(
                                minimum=1, maximum=50, value=10, step=1,
                                label="Max Hits",
                            )
                            blast_btn = gr.Button(
                                "🚀  Run BLAST",
                                variant="primary",
                            )
                            gr.Markdown(
                                "*BLAST searches may take 30–60 seconds.*",
                                elem_classes=["md-output"],
                            )

                    with gr.Column(scale=2):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>📋</span>BLAST Results</div>")
                            blast_results = gr.Markdown(
                                elem_classes=["md-output"],
                            )

                blast_btn.click(
                    fn=run_blast,
                    inputs=[blast_seq, blast_program, blast_db, blast_hits],
                    outputs=[blast_results],
                )

            # ═══════════════ Tab 6: Paper Parser ═══════════════
            with gr.Tab("Paper Parser", id="parser"):
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1, min_width=320):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>📂</span>Upload</div>")
                            paper_file = gr.File(
                                label="PDF or CAJ File",
                                file_types=[".pdf", ".caj", ".kdh", ".nh"],
                            )
                            parse_btn = gr.Button(
                                "📖  Parse Paper",
                                variant="primary",
                            )
                            gr.Markdown(
                                "*Supported: PDF, CAJ (CNKI), KDH, NH*",
                                elem_classes=["md-output"],
                            )

                    with gr.Column(scale=2):
                        with gr.Group(elem_classes=["panel"]):
                            gr.Markdown("<div class='bc-card-title'><span class='icon'>📄</span>Extracted Content</div>")
                            paper_results = gr.Markdown(
                                elem_classes=["md-output"],
                            )

                parse_btn.click(
                    fn=parse_uploaded_paper,
                    inputs=[paper_file],
                    outputs=[paper_results],
                )

        # ── Footer ──
        gr.HTML("""
        <div class="bc-footer">
            <strong>Biological Code</strong> &mdash; Open-source AI Copilot for biological researchers<br>
            Powered by <a href="https://deepseek.com" target="_blank">DeepSeek V4</a> &middot;
            Data from <a href="https://ncbi.nlm.nih.gov" target="_blank">NCBI</a>,
            <a href="https://uniprot.org" target="_blank">UniProt</a>,
            <a href="https://alphafold.ebi.ac.uk" target="_blank">AlphaFold</a>,
            <a href="https://kegg.jp" target="_blank">KEGG</a> &middot;
            <a href="https://github.com/wjyxiaojiu-del/biological-code" target="_blank">GitHub</a>
        </div>
        """)

    return demo


def main() -> None:
    """Launch the web UI."""
    demo = build_ui()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        theme=_THEME,
    )


if __name__ == "__main__":
    main()
