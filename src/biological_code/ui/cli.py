"""Rich CLI interface for Biological Code."""

import sys

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from biological_code.agents.router import IntentRouter
from biological_code.memory.manager import MemoryManager
from biological_code.tools.blast import blast_search
from biological_code.tools.caj_parser import parse_caj_file
from biological_code.tools.ncbi import search_pubmed
from biological_code.tools.pdf_parser import parse_paper_pdf
from biological_code.tools.registry import get_call_log
from biological_code.tools.uniprot import search_uniprot

app = typer.Typer(
    name="bio",
    help="Biological Code - AI Copilot for biological research",
    add_completion=False,
)
console = Console()

# Initialize router (tools auto-register via @bio_tool decorator)
router = IntentRouter()


def _print_banner() -> None:
    """Print the CLI banner."""
    from rich.rule import Rule
    from rich.text import Text

    console.print()
    console.print(Rule(style="cyan"))
    console.print()

    title = Text()
    title.append("  ", style="bold")
    title.append("B I O L O G I C A L   C O D E", style="bold cyan")
    console.print(title, justify="center")

    subtitle = Text("AI Copilot for Biological Researchers", style="dim")
    console.print(subtitle, justify="center")
    console.print()

    info = Text()
    info.append("  NCBI  ", style="bold white on dark_cyan")
    info.append("  UniProt  ", style="bold white on dark_green")
    info.append("  AlphaFold  ", style="bold white on dark_magenta")
    info.append("  "PubMed"  ", style="bold white on dark_goldenrod")
    info.append("  BLAST  ", style="bold white on dark_red")
    console.print(info, justify="center")
    console.print()

    console.print(Rule(style="cyan"))
    console.print(
        "[dim]  Powered by DeepSeek-V4-Pro  |  "
        "Type [bold]exit[/bold] to quit  |  "
        "Memory-enabled[/dim]"
    )
    console.print()


def _build_memory_context(memory: MemoryManager, query: str) -> str | None:
    """Build context string from cross-memory search results."""
    results = memory.cross_memory_search(query)

    parts = []

    # Episodic: relevant past conversations
    episodic_hits = results.get("episodic", [])
    if episodic_hits:
        past_context = "\n".join(
            f"  - [{h.get('role', '?')}] {h.get('content', '')[:200]}"
            for h in episodic_hits[:2]
        )
        parts.append(f"Relevant past conversations:\n{past_context}")

    # Semantic: related papers
    semantic_hits = results.get("semantic", [])
    if semantic_hits:
        paper_context = "\n".join(
            f"  - {h.get('metadata', {}).get('title', 'Untitled')} "
            f"(distance: {h.get('distance', 0):.2f})"
            for h in semantic_hits[:2]
        )
        parts.append(f"Related papers in your knowledge base:\n{paper_context}")

    return "\n\n".join(parts) if parts else None


def _print_tool_call_log() -> None:
    """Display tool call log as a table after agent response."""
    call_log = get_call_log()
    records = call_log.to_dicts()
    if not records:
        return

    table = Table(title="Tool Call Log", show_lines=True, title_style="bold cyan")
    table.add_column("#", style="dim", justify="right")
    table.add_column("Tool", style="cyan", no_wrap=True)
    table.add_column("Agent", style="green")
    table.add_column("Status", justify="center")
    table.add_column("Latency", justify="right")
    table.add_column("Arguments", style="dim")

    for i, r in enumerate(records, 1):
        status = "[green]OK[/green]" if r["success"] else "[red]FAIL[/red]"
        args_str = str(r["arguments"])[:60]
        table.add_row(
            str(i),
            r["tool"],
            r["agent"],
            status,
            f"{r['latency_ms']:.0f}ms",
            args_str,
        )

    # Summary line
    summary = call_log.summary()
    table.add_section()
    table.add_row(
        "",
        "[bold]Total[/bold]",
        "",
        f"{summary['success_count']}/{summary['total_calls']}",
        f"{summary['avg_latency_ms']:.0f}ms",
        "",
    )

    console.print(table)


@app.command()
def chat(
    model: str | None = typer.Option(None, "--model", "-m", help="Override model name"),
    reasoning: str | None = typer.Option(
        None, "--reasoning", "-r", help="Reasoning effort: none/high/max"
    ),
) -> None:
    """Start an interactive chat session with memory."""
    _print_banner()

    # Initialize memory for this session
    memory = MemoryManager()
    console.print(f"[dim]Session: {memory.session_id}[/dim]")

    while True:
        try:
            user_input = Prompt.ask("\n[bold green]You[/bold green]")
        except (EOFError, KeyboardInterrupt):
            memory.end_session()
            memory.close()
            console.print("\n[yellow]Session saved. Goodbye![/yellow]")
            break

        user_input = user_input.strip()
        if user_input.lower() in ("exit", "quit", "q"):
            memory.end_session()
            memory.close()
            console.print("[yellow]Session saved. Goodbye![/yellow]")
            break

        if not user_input:
            continue

        # Record user message
        memory.record_user(user_input)

        # Build memory context for the agent
        memory_context = _build_memory_context(memory, user_input)

        # Show thinking indicator
        with console.status("[bold blue]Biological Code is thinking...[/bold blue]"):
            try:
                response = router.run(user_input, memory_context=memory_context)
            except Exception as e:
                console.print(f"[bold red]Error:[/bold red] {e}")
                continue

        # Record assistant response
        memory.record_assistant(response)

        # Auto-summarize if conversation is getting long
        summary = memory.auto_summarize_if_needed()
        if summary:
            console.print(
                f"\n[dim]Session summarized and archived. "
                f"New session: {memory.session_id}[/dim]"
            )

        # Display response
        console.print(Panel(
            Markdown(response),
            title="[bold cyan]Biological Code[/bold cyan]",
            border_style="cyan",
        ))

        # Show tool call log for transparency
        _print_tool_call_log()


@app.command()
def ask(
    question: str = typer.Argument(..., help="Your biological question"),
    model: str | None = typer.Option(None, "--model", "-m"),
) -> None:
    """Ask a single question and get an answer."""
    with console.status("[bold blue]Analyzing...[/bold blue]"):
        response = router.run(question)

    console.print(Panel(
        Markdown(response), title="[bold cyan]Answer[/bold cyan]", border_style="cyan"
    ))
    _print_tool_call_log()


@app.command()
def search(
    query: str = typer.Argument(..., help="Search query"),
    source: str = typer.Option(
        "pubmed", "--source", "-s", help="Source: pubmed/uniprot/alphafold/kegg/blast"
    ),
    max_results: int = typer.Option(10, "--limit", "-l", help="Max results"),
) -> None:
    """Quick search biological databases."""
    table = Table(title=f"Search Results: {query}", show_lines=True)

    if source == "pubmed":
        table.add_column("PMID", style="cyan", no_wrap=True)
        table.add_column("Title", style="white")
        table.add_column("Journal", style="dim")
        table.add_column("Year", style="green", justify="right")

        try:
            result = search_pubmed(query, max_results)
            for article in result.get("articles", []):
                table.add_row(
                    article.get("pmid", "N/A"),
                    article.get("title", "N/A"),
                    article.get("journal", "N/A"),
                    article.get("pub_date", "N/A"),
                )
        except Exception as e:
            console.print(f"[red]Search failed: {e}[/red]")
            return

    elif source == "uniprot":
        table.add_column("Accession", style="cyan")
        table.add_column("Protein Name", style="white")
        table.add_column("Gene", style="green")
        table.add_column("Length", justify="right")

        try:
            result = search_uniprot(query, max_results=max_results)
            for prot in result.get("proteins", []):
                table.add_row(
                    prot.get("accession", "N/A"),
                    prot.get("protein_name", "N/A"),
                    ", ".join(prot.get("gene_names", [])),
                    str(prot.get("length", 0)),
                )
        except Exception as e:
            console.print(f"[red]Search failed: {e}[/red]")
            return

    elif source == "kegg":
        table.add_column("Pathway ID", style="cyan", no_wrap=True)
        table.add_column("Name", style="white")

        try:
            result = search_kegg_pathway(query)
            for pw in result.get("pathways", []):
                table.add_row(
                    pw.get("pathway_id", "N/A"),
                    pw.get("name", "N/A"),
                )
        except Exception as e:
            console.print(f"[red]Search failed: {e}[/red]")
            return

    elif source == "alphafold":
        console.print("[yellow]Use: bio search <uniprot_id> --source alphafold[/yellow]")
        return

    elif source == "blast":
        table.add_column("Accession", style="cyan", no_wrap=True)
        table.add_column("Title", style="white")
        table.add_column("E-value", style="green", justify="right")
        table.add_column("Identity %", style="yellow", justify="right")

        try:
            with console.status("[bold blue]Running BLAST search (may take 30-60s)...[/bold blue]"):
                result = blast_search(query, max_targets=max_results)
            for hit in result.get("hits", []):
                table.add_row(
                    hit.get("accession", "N/A"),
                    hit.get("title", "N/A")[:80],
                    f"{hit.get('evalue', 'N/A')}",
                    f"{hit.get('identity', 0)}%",
                )
        except Exception as e:
            console.print(f"[red]BLAST failed: {e}[/red]")
            return

    else:
        console.print(f"[red]Unknown source: {source}. Use: pubmed, uniprot, kegg[/red]")
        return

    console.print(table)


@app.command()
def version() -> None:
    """Show version information."""
    from biological_code import __version__

    console.print(f"[bold cyan]Biological Code[/bold cyan] version [green]{__version__}[/green]")
    console.print("[dim]Powered by DeepSeek-V4-Pro · MIT License[/dim]")


@app.command()
def pdf(
    file_path: str = typer.Argument(..., help="Path to the PDF or CAJ file"),
    max_pages: int = typer.Option(50, "--pages", "-p", help="Max pages to parse"),
) -> None:
    """Parse a scientific paper (PDF or CAJ) and extract structured sections."""
    import os

    if not os.path.exists(file_path):
        console.print(f"[red]File not found: {file_path}[/red]")
        return

    suffix = os.path.splitext(file_path)[1].lower()

    with console.status(f"[bold blue]Parsing {suffix.upper()[1:]} file...[/bold blue]"):
        try:
            if suffix == ".caj":
                result = parse_caj_file(file_path)
            else:
                result = parse_paper_pdf(file_path, max_pages)
        except Exception as e:
            console.print(f"[red]Failed to parse file: {e}[/red]")
            return

    if "error" in result:
        console.print(f"[red]{result['error']}[/red]")
        return

    # Display header info
    console.print(f"\n[bold cyan]Paper:[/bold cyan] {result.get('title', 'Unknown')}")
    if result.get("author"):
        console.print(f"[dim]Author: {result['author']}[/dim]")
    if result.get("doi"):
        console.print(f"[dim]DOI: {result['doi']}[/dim]")
    if result.get("pmid"):
        console.print(f"[dim]PMID: {result['pmid']}[/dim]")
    if result.get("keywords"):
        console.print(f"[dim]Keywords: {', '.join(result['keywords'])}[/dim]")
    pages = result.get('page_count', 0)
    sections = ', '.join(result.get('sections_found', []))
    console.print(f"[dim]Pages: {pages} | Sections: {sections}[/dim]")

    # Display sections
    if result.get("abstract"):
        console.print(Panel(
            Markdown(result["abstract"][:2000]),
            title="[bold]Abstract[/bold]",
            border_style="green",
        ))

    if result.get("methods"):
        console.print(Panel(
            Markdown(result["methods"][:2000]),
            title="[bold]Methods[/bold]",
            border_style="blue",
        ))

    if result.get("results"):
        console.print(Panel(
            Markdown(result["results"][:2000]),
            title="[bold]Results[/bold]",
            border_style="cyan",
        ))

    if result.get("conclusion"):
        console.print(Panel(
            Markdown(result["conclusion"][:1500]),
            title="[bold]Conclusion[/bold]",
            border_style="yellow",
        ))

    # Display references
    refs = result.get("references", [])
    if refs:
        console.print(f"\n[bold]References ({len(refs)}):[/bold]")
        for ref in refs[:10]:
            console.print(f"  [{ref.get('number', '?')}] {ref.get('text', '')[:120]}")
        if len(refs) > 10:
            console.print(f"  [dim]... and {len(refs) - 10} more[/dim]")


@app.command()
def doctor() -> None:
    """Check environment health: dependencies, API keys, and connectivity."""

    table = Table(title="Biological Code Environment Check", show_lines=True)
    table.add_column("Check", style="cyan", no_wrap=True)
    table.add_column("Status", justify="center")
    table.add_column("Details")

    # Python version
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 11)
    table.add_row(
        "Python Version",
        "[green]OK[/green]" if py_ok else "[red]FAIL[/red]",
        f"{py_ver} ({'>=3.11 required' if not py_ok else 'OK'})",
    )

    # API Key
    from biological_code.config import get_settings
    settings = get_settings()
    has_key = bool(settings.deepseek_api_key)
    table.add_row(
        "DeepSeek API Key",
        "[green]OK[/green]" if has_key else "[yellow]MISSING[/yellow]",
        "Set DEEPSEEK_API_KEY in .env" if not has_key else "Configured",
    )

    # NCBI API Key
    has_ncbi_key = bool(settings.ncbi_api_key)
    table.add_row(
        "NCBI API Key",
        "[green]OK[/green]" if has_ncbi_key else "[yellow]MISSING[/yellow]",
        "3 req/s (10/s with key)" if not has_ncbi_key else "10 req/s",
    )

    # Dependencies
    deps = [
        ("biopython", "Bio.Seq", "Sequence analysis tools"),
        ("primer3-py", "primer3", "Primer design"),
        ("pypdf", "pypdf", "PDF parsing"),
        ("chromadb", "chromadb", "Semantic memory (optional)"),
        ("sentence-transformers", "sentence_transformers", "Embeddings (optional)"),
                ("rich", "rich", "CLI output"),
        ("typer", "typer", "CLI framework"),
    ]
    for pkg_name, import_name, purpose in deps:
        try:
            __import__(import_name)
            table.add_row(pkg_name, "[green]OK[/green]", purpose)
        except ImportError:
            is_optional = "optional" in purpose.lower()
            status = "[yellow]SKIP[/yellow]" if is_optional else "[red]MISSING[/red]"
            fix = f"pip install {pkg_name}"
            table.add_row(pkg_name, status, f"{purpose} — {fix}")

    # Network connectivity
    import httpx
    endpoints = [
        ("PubMed API", "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/einfo.fcgi?retmode=json"),
        ("UniProt API", "https://rest.uniprot.org/uniprotkb/search?query=TP53&limit=1"),
        (""PubMed" API", "https://rest.kegg.jp/info/pathway"),
    ]
    for name, url in endpoints:
        try:
            with httpx.Client(timeout=10) as client:
                resp = client.get(url)
                ok = resp.status_code < 400
                table.add_row(
                    name,
                    "[green]OK[/green]" if ok else f"[red]{resp.status_code}[/red]",
                    url.split("/")[2],
                )
        except Exception as e:
            table.add_row(name, "[red]FAIL[/red]", str(e)[:60])

    # File system
    from pathlib import Path
    data_dir = Path(settings.chroma_db_path).parent
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        table.add_row("Data Directory", "[green]OK[/green]", str(data_dir.absolute()))
    except Exception as e:
        table.add_row("Data Directory", "[red]FAIL[/red]", str(e))

    console.print(table)

    # Summary
    has_critical_fail = not py_ok or not has_key
    if has_critical_fail:
        console.print(
            "\n[bold red]Critical issues found. "
            "Fix the items above before using Biological Code.[/bold red]"
        )
    else:
        console.print("\n[bold green]Environment looks good![/bold green]")
        if not has_key:
            console.print("[dim]Note: Some features require a DeepSeek API key.[/dim]")


@app.command()
def eval_cmd(
    category: str | None = typer.Option(
        None, "--category", "-c", help="Filter: literature/experiment/bioinfo/mixed/edge"
    ),
    difficulty: str | None = typer.Option(
        None, "--difficulty", "-d", help="Filter: easy/normal/hard"
    ),
    output: str | None = typer.Option(None, "--output", "-o", help="Export JSON to file"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show progress"),
    mock: bool = typer.Option(False, "--mock", "-m", help="Offline mode with mock responses"),
    history: bool = typer.Option(False, "--history", "-H", help="Show benchmark history"),
) -> None:
    """Run Agent benchmark and show evaluation metrics."""
        
    tracker = RegressionTracker()

    if history:
        table = tracker.history_table(last_n=20)
        console.print(Panel(
            Markdown(table),
            title="[bold cyan]Benchmark History[/bold cyan]",
            border_style="cyan",
        ))
        return

    runner = BenchmarkRunner(router, mock=mock, tracker=tracker)

    mode_label = "mock (offline)" if mock else "live"
    with console.status(f"[bold blue]Running benchmark ({mode_label})...[/bold blue]"):
        if category:
            runner.run_category(category, verbose=verbose)
        elif difficulty:
            runner.run_difficulty(difficulty, verbose=verbose)
        else:
            runner.run_all(verbose=verbose)

    # Print report
    console.print()
    console.print(Panel(
        Markdown(runner.report()),
        title="[bold cyan]Agent Benchmark Report[/bold cyan]",
        border_style="cyan",
    ))

    if output:
        runner.export_json(output)
        console.print(f"\n[dim]Results exported to {output}[/dim]")


# Register with proper command name
app.command(name="eval")(eval_cmd)


@app.command()
def web(
    port: int = typer.Option(7860, "--port", "-p", help="Port for web server"),
    share: bool = typer.Option(False, "--share", help="Create public Gradio link"),
) -> None:
    """Launch the Gradio web interface."""
    from biological_code.ui.web import build_ui

    console.print("[bold cyan]Starting Biological Code Web UI...[/bold cyan]")
    demo = build_ui()
    demo.launch(server_name="0.0.0.0", server_port=port, share=share)


def main() -> None:
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
