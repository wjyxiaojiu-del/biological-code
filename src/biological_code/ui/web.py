"""Gradio Web UI for Biological Code."""

import os
import tempfile
from typing import Generator

import gradio as gr

from biological_code.agents.router import IntentRouter
from biological_code.memory.manager import MemoryManager
from biological_code.tools.ncbi import search_pubmed, fetch_pubmed_abstract
from biological_code.tools.uniprot import search_uniprot
from biological_code.tools.alphafold import get_alphafold_structure
from biological_code.tools.kegg import search_kegg_pathway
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

        # Record user message and get memory context
        mem.record_user(message)
        memory_context = _build_memory_context(mem, message)

        response = r.run(message, memory_context=memory_context)

        # Record assistant response
        mem.record_assistant(response)

        # Auto-summarize if needed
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


def search_database(
    query: str, source: str, max_results: int
) -> tuple[str, str]:
    """Search biological databases and return results."""
    if not query.strip():
        return "Please enter a search query.", ""

    try:
        if source == "PubMed":
            result = search_pubmed(query, max_results)
            articles = result.get("articles", [])
            if not articles:
                return "No results found.", ""

            md = f"### Found {result.get('total_count', 0)} results\n\n"
            for a in articles:
                md += (
                    f"**{a.get('title', 'N/A')}**\n"
                    f"- PMID: `{a.get('pmid', 'N/A')}`\n"
                    f"- Journal: {a.get('journal', 'N/A')} ({a.get('pub_date', 'N/A')})\n"
                    f"- Authors: {', '.join(a.get('authors', []))}\n\n"
                )
            return md, ""

        elif source == "UniProt":
            result = search_uniprot(query, max_results=max_results)
            proteins = result.get("proteins", [])
            if not proteins:
                return "No results found.", ""

            md = f"### Found {result.get('total', 0)} proteins\n\n"
            for p in proteins:
                md += (
                    f"**{p.get('protein_name', 'N/A')}**\n"
                    f"- Accession: `{p.get('accession', 'N/A')}`\n"
                    f"- Genes: {', '.join(p.get('gene_names', []))}\n"
                    f"- Organism: {p.get('organism', 'N/A')}\n"
                    f"- Length: {p.get('length', 0)} aa\n\n"
                )
            return md, ""

        elif source == "KEGG":
            result = search_kegg_pathway(query)
            pathways = result.get("pathways", [])
            if not pathways:
                return "No results found.", ""

            md = f"### Found {result.get('total', 0)} pathways\n\n"
            for p in pathways:
                md += (
                    f"**{p.get('name', 'N/A')}**\n"
                    f"- ID: `{p.get('pathway_id', 'N/A')}`\n"
                    f"- [View on KEGG]({p.get('url', '')})\n\n"
                )
            return md, ""

        else:
            return f"Unknown source: {source}", ""

    except Exception as e:
        return f"Search failed: {e}", ""


def get_paper_detail(pmid: str) -> str:
    """Fetch and display a paper's abstract."""
    if not pmid.strip():
        return "Please enter a PMID."

    try:
        result = fetch_pubmed_abstract(pmid.strip())
        if "error" in result:
            return f"Error: {result['error']}"

        md = f"## {result.get('title', 'N/A')}\n\n"
        md += f"**PMID:** `{result.get('pmid', 'N/A')}`\n"
        md += f"**Journal:** {result.get('journal', 'N/A')} ({result.get('year', 'N/A')})\n"
        md += f"**Authors:** {', '.join(result.get('authors', []))}\n"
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
        md += f"| Property | Value |\n|----------|-------|\n"
        md += f"| Header | {result.get('header', 'unnamed')} |\n"
        md += f"| Length | {result.get('length', 0)} bp |\n"
        md += f"| GC Content | {result.get('gc_content', 0)}% |\n"
        md += f"| A | {result.get('a_count', 0)} |\n"
        md += f"| T | {result.get('t_count', 0)} |\n"
        md += f"| G | {result.get('g_count', 0)} |\n"
        md += f"| C | {result.get('c_count', 0)} |\n"
        return md

    except Exception as e:
        return f"Analysis failed: {e}"


def parse_uploaded_paper(file_path) -> str:
    """Parse an uploaded PDF or CAJ paper."""
    if not file_path:
        return "Please upload a PDF or CAJ file."

    import os
    # Gradio may pass a TemporaryFileWrapper object instead of a string path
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

    # Build markdown output
    md = f"## {result.get('title', 'Unknown Title')}\n\n"

    # Metadata line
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
    md += f"**Sections:** {', '.join(result.get('sections_found', []))}\n\n"

    # Sections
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
            md += f"### {title}\n\n{content[:2500]}\n\n"

    # References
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


def build_ui() -> gr.Blocks:
    """Build the Gradio interface."""
    with gr.Blocks(
        title="Biological Code",
        theme=gr.themes.Soft(),
        css="""
        .main-header { text-align: center; margin-bottom: 20px; }
        .main-header h1 { color: #0891b2; }
        """,
    ) as demo:
        gr.HTML("""
        <div class="main-header">
            <h1>Biological Code</h1>
            <p>AI Copilot for Biological Researchers</p>
        </div>
        """)

        with gr.Tabs():
            # Tab 1: Chat
            with gr.Tab("Chat"):
                gr.Markdown("Ask anything about biology — experiment design, literature review, sequence analysis.")
                chatbot = gr.ChatInterface(
                    fn=chat_respond,
                    examples=[
                        "Design a CRISPR experiment to knock out TP53 in HCT116 cells",
                        "Summarize recent papers on ferroptosis in liver cancer",
                        "What is the structure of BRCA1 protein?",
                        "Find KEGG pathways related to apoptosis",
                    ],
                    cache_examples=False,
                )

            # Tab 2: Database Search
            with gr.Tab("Database Search"):
                with gr.Row():
                    with gr.Column(scale=2):
                        search_query = gr.Textbox(
                            label="Search Query",
                            placeholder="e.g., TP53, CRISPR, apoptosis",
                        )
                        with gr.Row():
                            search_source = gr.Radio(
                                choices=["PubMed", "UniProt", "KEGG"],
                                value="PubMed",
                                label="Database",
                            )
                            search_limit = gr.Slider(
                                minimum=1, maximum=20, value=5, step=1,
                                label="Max Results",
                            )
                        search_btn = gr.Button("Search", variant="primary")

                    with gr.Column(scale=3):
                        search_results = gr.Markdown(label="Results")

                search_btn.click(
                    fn=search_database,
                    inputs=[search_query, search_source, search_limit],
                    outputs=[search_results, search_results],
                )

            # Tab 3: Paper Reader
            with gr.Tab("Paper Reader"):
                with gr.Row():
                    with gr.Column(scale=1):
                        pmid_input = gr.Textbox(
                            label="PubMed ID (PMID)",
                            placeholder="e.g., 38123456",
                        )
                        fetch_btn = gr.Button("Fetch Abstract", variant="primary")

                    with gr.Column(scale=2):
                        paper_display = gr.Markdown(label="Paper Details")

                fetch_btn.click(
                    fn=get_paper_detail,
                    inputs=[pmid_input],
                    outputs=[paper_display],
                )

            # Tab 4: Sequence Analysis
            with gr.Tab("Sequence Analysis"):
                seq_input = gr.Textbox(
                    label="DNA Sequence",
                    placeholder="Paste your DNA sequence here (FASTA or raw)...",
                    lines=6,
                )
                analyze_btn = gr.Button("Analyze", variant="primary")
                seq_results = gr.Markdown(label="Results")

                analyze_btn.click(
                    fn=analyze_sequence,
                    inputs=[seq_input],
                    outputs=[seq_results],
                )

            # Tab 5: Paper Parser (PDF + CAJ)
            with gr.Tab("Paper Parser"):
                gr.Markdown("Upload a scientific paper (PDF or CAJ from CNKI) to extract structured sections.")
                with gr.Row():
                    with gr.Column(scale=1):
                        paper_file = gr.File(
                            label="Upload PDF or CAJ",
                            file_types=[".pdf", ".caj", ".kdh", ".nh"],
                        )
                        parse_btn = gr.Button("Parse Paper", variant="primary")

                    with gr.Column(scale=2):
                        paper_results = gr.Markdown(label="Extracted Content")

                parse_btn.click(
                    fn=parse_uploaded_paper,
                    inputs=[paper_file],
                    outputs=[paper_results],
                )

        return demo


def main() -> None:
    """Launch the web UI."""
    demo = build_ui()
    demo.launch(server_name="0.0.0.0", server_port=7860)


if __name__ == "__main__":
    main()
