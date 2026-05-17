"""Gradio Web UI for Biological Code."""

import os
from typing import Generator

import gradio as gr

from biological_code.agents.router import IntentRouter
from biological_code.memory.manager import MemoryManager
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
        md += f"| Property | Value |\n|:---|:---|\n"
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
        md += f"| `{result.get('query_id', '')}` | {result.get('program', '')} "
        md += f"| {result.get('database', '')} | {result.get('hits_found', 0)} |\n\n"

        md += "| # | Accession | Title | E-value | Identity | Alignment |\n"
        md += "|:---|:---|:---|:---|:---|:---|\n"
        for i, h in enumerate(hits[:15], 1):
            title_short = h.get('title', 'N/A')[:80]
            md += (
                f"| {i} | `{h.get('accession', 'N/A')}` "
                f"| {title_short} "
                f"| {h.get('evalue', 'N/A')} "
                f"| {h.get('identity', 0)}% "
                f"| {h.get('alignment_length', 0)} bp |\n"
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

    md += f"**Pages:** {result.get('page_count', 0)} | "
    md += f"**Sections:** {', '.join(result.get('sections_found', []))}\n\n---\n\n"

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


# ── Custom CSS ──

CUSTOM_CSS = """
/* ── Global ── */
.gradio-container {
    max-width: 1200px !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}

/* ── Header ── */
.main-header {
    text-align: center;
    padding: 28px 20px 20px;
    margin-bottom: 8px;
    background: linear-gradient(135deg, #0e7490 0%, #06b6d4 40%, #22d3ee 70%, #a5f3fc 100%);
    border-radius: 16px;
    color: white;
    position: relative;
    overflow: hidden;
}
.main-header::before {
    content: '';
    position: absolute;
    top: -50%; left: -50%;
    width: 200%; height: 200%;
    background: radial-gradient(circle at 30% 50%, rgba(255,255,255,0.08) 0%, transparent 50%);
    pointer-events: none;
}
.main-header h1 {
    font-size: 2.2em;
    font-weight: 800;
    margin: 0;
    letter-spacing: -0.5px;
    text-shadow: 0 2px 8px rgba(0,0,0,0.15);
}
.main-header .subtitle {
    font-size: 1.05em;
    opacity: 0.92;
    margin-top: 6px;
    font-weight: 400;
}
.main-header .tagline {
    font-size: 0.82em;
    opacity: 0.72;
    margin-top: 10px;
    font-style: italic;
}
.header-badges {
    display: flex;
    justify-content: center;
    gap: 10px;
    margin-top: 14px;
    flex-wrap: wrap;
}
.header-badges span {
    background: rgba(255,255,255,0.18);
    backdrop-filter: blur(8px);
    padding: 4px 14px;
    border-radius: 20px;
    font-size: 0.78em;
    font-weight: 500;
    border: 1px solid rgba(255,255,255,0.2);
}

/* ── Tabs ── */
.tabs > .tab-nav {
    border-bottom: 2px solid #e2e8f0 !important;
    gap: 2px !important;
}
.tabs > .tab-nav > button {
    border-radius: 10px 10px 0 0 !important;
    padding: 10px 20px !important;
    font-weight: 600 !important;
    font-size: 0.92em !important;
    border: none !important;
    transition: all 0.2s ease !important;
    color: #64748b !important;
}
.tabs > .tab-nav > button.selected {
    background: linear-gradient(135deg, #0e7490, #06b6d4) !important;
    color: white !important;
    box-shadow: 0 -2px 10px rgba(6,182,212,0.25) !important;
}
.tabs > .tab-nav > button:hover:not(.selected) {
    background: #f0fdfa !important;
    color: #0e7490 !important;
}

/* ── Cards ── */
.tool-card {
    background: white;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    transition: box-shadow 0.2s ease;
}
.tool-card:hover {
    box-shadow: 0 4px 16px rgba(0,0,0,0.08);
}
.card-title {
    font-size: 1.05em;
    font-weight: 700;
    color: #0e7490;
    margin-bottom: 12px;
    display: flex;
    align-items: center;
    gap: 8px;
}

/* ── Buttons ── */
.btn-primary {
    background: linear-gradient(135deg, #0e7490, #06b6d4) !important;
    border: none !important;
    font-weight: 600 !important;
    border-radius: 10px !important;
    padding: 10px 24px !important;
    transition: all 0.2s ease !important;
    box-shadow: 0 2px 8px rgba(6,182,212,0.3) !important;
}
.btn-primary:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 16px rgba(6,182,212,0.4) !important;
}

/* ── Input fields ── */
textarea, input[type="text"] {
    border-radius: 10px !important;
    border: 1.5px solid #cbd5e1 !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}
textarea:focus, input[type="text"]:focus {
    border-color: #06b6d4 !important;
    box-shadow: 0 0 0 3px rgba(6,182,212,0.12) !important;
}

/* ── Markdown output ── */
.md-output {
    line-height: 1.7 !important;
}
.md-output h2 {
    color: #0e7490 !important;
    border-bottom: 2px solid #e0f2fe;
    padding-bottom: 8px;
    margin-top: 20px !important;
}
.md-output h3 {
    color: #0f766e !important;
    margin-top: 16px !important;
}
.md-output code {
    background: #f0fdfa !important;
    color: #0e7490 !important;
    padding: 2px 6px !important;
    border-radius: 4px !important;
    font-size: 0.9em !important;
}
.md-output table {
    border-radius: 8px;
    overflow: hidden;
}
.md-output th {
    background: #f0fdfa !important;
    color: #0e7490 !important;
    font-weight: 600 !important;
}

/* ── Chat ── */
.chatbot {
    border-radius: 12px !important;
    border: 1px solid #e2e8f0 !important;
}

/* ── File upload ── */
.file-upload {
    border: 2px dashed #cbd5e1 !important;
    border-radius: 12px !important;
    transition: border-color 0.2s ease !important;
}
.file-upload:hover {
    border-color: #06b6d4 !important;
}

/* ── Footer ── */
.footer {
    text-align: center;
    padding: 16px;
    color: #94a3b8;
    font-size: 0.82em;
    margin-top: 20px;
    border-top: 1px solid #f1f5f9;
}
.footer a {
    color: #0e7490;
    text-decoration: none;
}
.footer a:hover {
    text-decoration: underline;
}

/* ── Responsive ── */
@media (max-width: 768px) {
    .main-header h1 { font-size: 1.6em; }
    .header-badges { gap: 6px; }
    .header-badges span { font-size: 0.7em; padding: 3px 10px; }
}
"""


def build_ui() -> gr.Blocks:
    """Build the Gradio interface."""
    with gr.Blocks(
        title="Biological Code",
        theme=gr.themes.Soft(
            primary_hue="cyan",
            secondary_hue="teal",
            neutral_hue="slate",
            font=gr.themes.GoogleFont("Inter"),
        ),
        css=CUSTOM_CSS,
    ) as demo:

        # ── Header ──
        gr.HTML("""
        <div class="main-header">
            <h1>Biological Code</h1>
            <p class="subtitle">AI Copilot for Biological Researchers</p>
            <p class="tagline">"The most important thing in science is not so much to obtain new facts as to discover new ways of thinking about them."</p>
            <div class="header-badges">
                <span>NCBI PubMed</span>
                <span>UniProt</span>
                <span>AlphaFold</span>
                <span>KEGG</span>
                <span>BLAST</span>
                <span>BioPython</span>
                <span>DeepSeek V4</span>
            </div>
        </div>
        """)

        with gr.Tabs() as tabs:
            # ── Tab 1: AI Chat ──
            with gr.Tab("AI Chat", id="chat"):
                gr.Markdown(
                    "Ask anything about biology — experiment design, literature review, "
                    "sequence analysis, pathway exploration. The AI remembers your research context.",
                )
                chatbot = gr.ChatInterface(
                    fn=chat_respond,
                    examples=[
                        "Design a CRISPR experiment to knock out TP53 in HCT116 cells",
                        "Summarize recent papers on ferroptosis in liver cancer (2025-2026)",
                        "What is the structure of BRCA1 protein? Find it on AlphaFold",
                        "Find KEGG pathways related to apoptosis and explain the key genes",
                        "Analyze this sequence: ATGAAATTTGGCCCTATGAAATTTGGCCC",
                    ],
                    cache_examples=False,
                )

            # ── Tab 2: Database Search ──
            with gr.Tab("Database Search", id="search"):
                gr.Markdown("Search across multiple biological databases from a single interface.")
                with gr.Row(equal_height=False):
                    with gr.Column(scale=2, min_width=320):
                        with gr.Group():
                            gr.Markdown("#### Search Parameters")
                            search_query = gr.Textbox(
                                label="Query",
                                placeholder="e.g., TP53, CRISPR, apoptosis, ATGCGACTAGC...",
                                lines=1,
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
                                "Search",
                                variant="primary",
                                elem_classes=["btn-primary"],
                            )

                    with gr.Column(scale=3):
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

            # ── Tab 3: Paper Reader ──
            with gr.Tab("Paper Reader", id="paper"):
                gr.Markdown("Fetch and read scientific papers by PubMed ID.")
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1, min_width=280):
                        with gr.Group():
                            gr.Markdown("#### Lookup")
                            pmid_input = gr.Textbox(
                                label="PubMed ID (PMID)",
                                placeholder="e.g., 38123456",
                            )
                            fetch_btn = gr.Button(
                                "Fetch Paper",
                                variant="primary",
                                elem_classes=["btn-primary"],
                            )
                            gr.Markdown(
                                "*Tip: Find PMIDs at [pubmed.ncbi.nlm.nih.gov](https://pubmed.ncbi.nlm.nih.gov)*",
                            )

                    with gr.Column(scale=3):
                        paper_display = gr.Markdown(
                            label="Paper Details",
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

            # ── Tab 4: Sequence Analysis ──
            with gr.Tab("Sequence Analysis", id="seq"):
                gr.Markdown("Analyze DNA/RNA sequences — get GC content, nucleotide stats, and more.")
                with gr.Row(equal_height=False):
                    with gr.Column(scale=2):
                        with gr.Group():
                            gr.Markdown("#### Input Sequence")
                            seq_input = gr.Textbox(
                                label="DNA / RNA Sequence",
                                placeholder="Paste FASTA or raw sequence...\n>example\nATGCGACTAGCTAGCTAGCTAGC",
                                lines=8,
                            )
                            analyze_btn = gr.Button(
                                "Analyze Sequence",
                                variant="primary",
                                elem_classes=["btn-primary"],
                            )

                    with gr.Column(scale=3):
                        seq_results = gr.Markdown(
                            label="Analysis Results",
                            elem_classes=["md-output"],
                        )

                analyze_btn.click(
                    fn=analyze_sequence,
                    inputs=[seq_input],
                    outputs=[seq_results],
                )

            # ── Tab 5: BLAST Search ──
            with gr.Tab("BLAST", id="blast"):
                gr.Markdown(
                    "Run NCBI BLAST sequence similarity searches against nucleotide or protein databases."
                )
                with gr.Row(equal_height=False):
                    with gr.Column(scale=2, min_width=320):
                        with gr.Group():
                            gr.Markdown("#### BLAST Parameters")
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
                                "Run BLAST",
                                variant="primary",
                                elem_classes=["btn-primary"],
                            )
                            gr.Markdown(
                                "*Note: BLAST searches may take 30-60 seconds to complete.*",
                            )

                    with gr.Column(scale=3):
                        blast_results = gr.Markdown(
                            label="BLAST Results",
                            elem_classes=["md-output"],
                        )

                blast_btn.click(
                    fn=run_blast,
                    inputs=[blast_seq, blast_program, blast_db, blast_hits],
                    outputs=[blast_results],
                )

            # ── Tab 6: Paper Parser ──
            with gr.Tab("Paper Parser", id="parser"):
                gr.Markdown(
                    "Upload a scientific paper (PDF or CAJ from CNKI) to extract "
                    "title, abstract, methods, results, and references."
                )
                with gr.Row(equal_height=False):
                    with gr.Column(scale=1, min_width=280):
                        with gr.Group():
                            gr.Markdown("#### Upload")
                            paper_file = gr.File(
                                label="PDF or CAJ File",
                                file_types=[".pdf", ".caj", ".kdh", ".nh"],
                                elem_classes=["file-upload"],
                            )
                            parse_btn = gr.Button(
                                "Parse Paper",
                                variant="primary",
                                elem_classes=["btn-primary"],
                            )
                            gr.Markdown(
                                "*Supported: PDF, CAJ (CNKI), KDH, NH formats*",
                            )

                    with gr.Column(scale=3):
                        paper_results = gr.Markdown(
                            label="Extracted Content",
                            elem_classes=["md-output"],
                        )

                parse_btn.click(
                    fn=parse_uploaded_paper,
                    inputs=[paper_file],
                    outputs=[paper_results],
                )

        # ── Footer ──
        gr.HTML("""
        <div class="footer">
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
    demo.launch(server_name="0.0.0.0", server_port=7860)


if __name__ == "__main__":
    main()
