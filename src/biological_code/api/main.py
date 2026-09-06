"""FastAPI backend for Biological Code."""

from __future__ import annotations

import os
import tempfile
import time
from enum import StrEnum
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from biological_code.agents.router import IntentRouter
from biological_code.config import get_settings
from biological_code.tools.blast import blast_search
from biological_code.tools.caj_parser import parse_caj_file
from biological_code.tools.local.biopython_tools import parse_fasta
from biological_code.tools.ncbi import fetch_pubmed_abstract, search_pubmed
from biological_code.tools.pdf_parser import parse_paper_pdf
from biological_code.tools.registry import get_registry
from biological_code.tools.uniprot import search_uniprot
from biological_code.utils.cache import get_cache, get_llm_cache

# ─── Constants ────────────────────────────────────────────────────────────────

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB
ALLOWED_EXTENSIONS = {".pdf", ".caj"}

VALID_BLAST_PROGRAMS = {"blastn", "blastp", "blastx", "tblastn", "tblastx"}
VALID_BLAST_DATABASES = {
    "nt", "nr", "refseq_rna", "refseq_protein",
    "swissprot", "pdb", "env_nr", "env_nt",
}

# ─── App ──────────────────────────────────────────────────────────────────────


def _parse_cors_origins() -> list[str]:
    settings = get_settings()
    raw = settings.cors_origins.strip()
    if raw == "*":
        return ["*"]
    return [o.strip() for o in raw.split(",") if o.strip()]


app = FastAPI(
    title="Horticulture Code API",
    description="AI research assistant for horticultural science",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_router: IntentRouter | None = None


def get_router() -> IntentRouter:
    global _router
    if _router is None:
        _router = IntentRouter()
    return _router


# ─── Response Models ─────────────────────────────────────────────────────────


class ErrorDetail(BaseModel):
    """Standard error response."""
    error: str
    detail: str | None = None


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "ok"
    version: str = "1.0.0"
    deepseek_configured: bool = False
    uptime_s: float = 0.0


class CapabilitiesResponse(BaseModel):
    """Available capabilities."""
    sources: list[str] = []
    blast_programs: list[str] = []
    blast_databases: list[str] = []
    upload_max_mb: int = 20
    upload_extensions: list[str] = []
    agents: list[str] = []
    tools: list[dict[str, Any]] = []


class ChatResponse(BaseModel):
    """Chat endpoint response."""
    response: str
    intent: str | None = None
    tools_used: list[str] | None = None


class SearchSource(StrEnum):
    """Supported search sources."""
    pubmed = "PubMed"
    uniprot = "UniProt"
    kegg = "KEGG"
    blast = "BLAST"


class BlastRequest(BaseModel):
    """BLAST search request."""
    sequence: str = Field(..., min_length=10, description="Query sequence (min 10 residues)")
    program: str = Field(default="blastn", description="BLAST program")
    database: str = Field(default="nt", description="Target database")
    max_hits: int = Field(default=10, ge=1, le=50, description="Max hits (1-50)")


class SequenceRequest(BaseModel):
    """Sequence analysis request."""
    sequence: str = Field(..., min_length=1, description="DNA/RNA sequence")


_SOURCE_MAP = {
    "pubmed": "PubMed",
    "uniprot": "UniProt",
    "kegg": "KEGG",
    "blast": "BLAST",
}


class SearchRequest(BaseModel):
    """Search request with source enum."""
    query: str = Field(..., min_length=1, description="Search query")
    source: str = Field(default="PubMed", description="Search source")

    model_config = {"extra": "forbid"}

    def get_source(self) -> SearchSource:
        """Normalize source string to SearchSource enum."""
        normalized = _SOURCE_MAP.get(self.source.lower(), self.source)
        try:
            return SearchSource(normalized)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown source: {self.source}. Use: PubMed, UniProt, KEGG, BLAST",
            ) from None

    max_results: int = Field(default=5, ge=1, le=50)


class ChatRequest(BaseModel):
    """Chat request."""
    message: str = Field(..., min_length=1)
    history: list[dict[str, str]] | None = None


# ─── Startup ──────────────────────────────────────────────────────────────────

_start_time = time.time()


@app.on_event("startup")
def _load_caches() -> None:
    """Log cache state on startup and warm caches."""
    cache = get_cache()
    llm = get_llm_cache()
    n_tool = cache.stats["size"]
    n_llm = llm.stats["size"]
    print(f"[Cache] Loaded {n_tool} tool entries, {n_llm} LLM entries from disk")

    # Warm caches with common queries in background
    import threading
    threading.Thread(target=_warm_caches, daemon=True).start()


def _warm_caches() -> None:
    """Pre-fetch common queries to improve initial hit rate."""
        from biological_code.tools.ncbi import search_pubmed
    from biological_code.tools.uniprot import search_uniprot

    warm_targets = [
        (search_pubmed, {"query": "CRISPR gene editing", "max_results": 5}),
        (search_pubmed, {"query": "apoptosis", "max_results": 5}),
        (search_pubmed, {"query": "ferroptosis", "max_results": 5}),
        (search_pubmed, {"query": "single cell RNA sequencing", "max_results": 5}),
        (search_pubmed, {"query": "autophagy", "max_results": 5}),
        (search_uniprot, {"query": "TP53", "organism": "human"}),
        (# search_kegg_pathway - removed, {"query": "apoptosis"}),
    ]

    warmed = 0
    for func, kwargs in warm_targets:
        try:
            func(**kwargs)  # type: ignore[arg-type]
            warmed += 1
        except Exception:
            pass

    print(f"[Cache] Warmed {warmed}/{len(warm_targets)} common queries")


@app.on_event("shutdown")
def _save_caches() -> None:
    """Persist all caches to disk on shutdown."""
    tool_saved = get_cache().save_to_disk()
    llm_saved = get_llm_cache().save_to_disk()
    print(f"[Cache] Saved {tool_saved} tool entries, {llm_saved} LLM entries to disk")


# ─── Endpoints ────────────────────────────────────────────────────────────────


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        version="1.0.0",
        deepseek_configured=bool(settings.deepseek_api_key),
        uptime_s=round(time.time() - _start_time, 1),
    )


@app.get("/api/capabilities", response_model=CapabilitiesResponse)
def capabilities() -> CapabilitiesResponse:
    registry = get_registry()
    return CapabilitiesResponse(
        sources=[s.value for s in SearchSource],
        blast_programs=sorted(VALID_BLAST_PROGRAMS),
        blast_databases=sorted(VALID_BLAST_DATABASES),
        upload_max_mb=MAX_UPLOAD_BYTES // (1024 * 1024),
        upload_extensions=sorted(ALLOWED_EXTENSIONS),
        agents=["literature", "experiment", "bioinfo", "general"],
        tools=registry.tool_info_all(),
    )


@app.get("/api/status")
def status() -> dict[str, Any]:
    return {"status": "ok", "version": "1.0.0"}


@app.get("/api/cache/stats")
def cache_stats() -> dict[str, Any]:
    cache = get_cache()
    llm_cache = get_llm_cache()
    return {
        "global": cache.stats,
        "llm": llm_cache.stats,
        "per_tool": cache.per_tool_stats,
    }


# ─── Chat ─────────────────────────────────────────────────────────────────────


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    r = get_router()
    intent, _ = r.classify(req.message)

    # Layer 1: LLM cache — same question → same answer, zero LLM calls
    llm_cache = get_llm_cache()
    cached = llm_cache.get(req.message, intent=intent)
    if cached is not None:
        return ChatResponse(**cached)

    # Layer 2: Tool-result fast path — if cached data exists for this
    # intent, synthesize with Flash (1 cheap call) instead of full ReAct
    fast = _try_fast_synthesize(req.message, intent)
    if fast is not None:
        llm_cache.set(req.message, fast.model_dump(), intent=intent)
        return fast

    # Layer 3: Full ReAct loop (expensive, multiple LLM calls)
    response = r.run(req.message)
    tools_used = list({rec.tool_name for rec in new_records})
    result = ChatResponse(
        response=response,
        intent=intent,
        tools_used=tools_used,
    )

    llm_cache.set(req.message, result.model_dump(), intent=intent)
    return result


def _try_fast_synthesize(
    message: str, intent: str,
) -> ChatResponse | None:
    """Try to synthesize an answer from cached tool results.

    If we have fresh cached data for this intent category,
    use Flash model (1 call) instead of full ReAct (3-5 calls).
    Returns None if fast path is not possible.
    """
    from biological_code.models.deepseek import get_deepseek_client
    from biological_code.utils.cache import _Sentinel, get_cache

    # Intent → typical tool mapping
    intent_tools: dict[str, list[tuple[str, dict[str, Any]]]] = {
        "literature_review": [
            ("search_pubmed", {"query": message, "max_results": 5}),
        ],
        "sequence_analysis": [
            ("search_uniprot", {"query": message, "organism": "human"}),
        ],
        "pathway_analysis": [
            ("# search_kegg_pathway - removed", {"query": message}),
        ],
    }

    tool_specs = intent_tools.get(intent)
    if not tool_specs:
        return None

    # Check if ALL tool results are cached
    cache = get_cache()
    cached_results: list[dict[str, Any]] = []
    for tool_name, kwargs in tool_specs:
        hit = cache.get(tool_name, kwargs)
        if isinstance(hit, _Sentinel):
            return None  # Cache miss → can't fast-path
        cached_results.append({"tool": tool_name, "data": hit})

    # All tool data is cached → synthesize with Flash (1 call)
    try:
        client = get_deepseek_client()
        if not client.is_available:
            return None

        context = "\n\n".join(
            f"### {r['tool']} results:\n{r['data']}"
            for r in cached_results
        )
        prompt = (
            f"Based on the following cached data, answer the user's question.\n"
            f"Be concise and cite sources (PMIDs, UniProt IDs, etc.).\n\n"
            f"{context}\n\nUser question: {message}"
        )

        response = client.quick_chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=2048,
        )
        tools = [r["tool"] for r in cached_results]
        return ChatResponse(response=response, intent=intent, tools_used=tools)

    except Exception:
        return None  # Fall through to full ReAct


# ─── Search ───────────────────────────────────────────────────────────────────


@app.post("/api/search")
def search(req: SearchRequest) -> dict[str, Any]:
    query = req.query.strip()
    source = req.get_source()

    try:
        if source == SearchSource.pubmed:
            return search_pubmed(query, req.max_results)  # type: ignore[no-any-return]
        elif source == SearchSource.uniprot:
            return search_uniprot(query, max_results=req.max_results)  # type: ignore[no-any-return]
        elif source == SearchSource.kegg:
            return # search_kegg_pathway - removed(query)  # type: ignore[no-any-return]
        elif source == SearchSource.blast:
            return blast_search(query, max_targets=req.max_results)  # type: ignore[no-any-return]
        else:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown source: {source}",
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


# ─── Paper ────────────────────────────────────────────────────────────────────


@app.get("/api/paper/{pmid}")
def get_paper(pmid: str) -> dict[str, Any]:
    try:
        return fetch_pubmed_abstract(pmid.strip())  # type: ignore[no-any-return]
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


# ─── Sequence ─────────────────────────────────────────────────────────────────


@app.post("/api/sequence/analyze")
def analyze_sequence(req: SequenceRequest) -> dict[str, Any]:
    try:
        return parse_fasta(req.sequence)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


# ─── BLAST ────────────────────────────────────────────────────────────────────


@app.post("/api/blast")
def run_blast(req: BlastRequest) -> dict[str, Any]:
    program = req.program.lower()
    database = req.database.lower()

    if program not in VALID_BLAST_PROGRAMS:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid program '{program}'. Valid: {sorted(VALID_BLAST_PROGRAMS)}",
        )
    if database not in VALID_BLAST_DATABASES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid database '{database}'. Valid: {sorted(VALID_BLAST_DATABASES)}",
        )

    try:
        return blast_search(
            sequence=req.sequence,
            program=program,
            database=database,
            max_targets=req.max_hits,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


# ─── Paper Parser ─────────────────────────────────────────────────────────────


@app.post("/api/paper/parse")
async def parse_paper(file: UploadFile = File(...)) -> dict[str, Any]:  # noqa: B008
    filename = file.filename or ""
    suffix = os.path.splitext(filename)[1].lower()

    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(content)} bytes). Max: {MAX_UPLOAD_BYTES} bytes",
        )

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        result = parse_caj_file(tmp_path) if suffix == ".caj" else parse_paper_pdf(tmp_path)
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)) from e
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ─── RAG / Citation ────────────────────────────────────────────────────────


@app.get("/api/citation/{pmid}")
def trace_citations(pmid: str) -> dict[str, Any]:
    """Trace citation links for a paper (cites + cited_by)."""
    try:
        from biological_code.memory.manager import MemoryManager

        mm = MemoryManager()
        result = mm.trace_citations(pmid.strip())
        mm.close()
        return result
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.get("/api/rag/search")
def rag_search(
    query: str,
    n_results: int = 5,
    section: str | None = None,
) -> dict[str, Any]:
    """Search semantic memory with reranking.

    Args:
        query: Search query.
        n_results: Number of results (1-20).
        section: Filter by section (abstract, methods, results, etc.).
    """
    n_results = min(max(1, n_results), 20)
    try:
        from biological_code.memory.manager import MemoryManager

        mm = MemoryManager()
        results = mm.recall_similar(
            query,
            n_results=n_results,
            filter_section=section,
            rerank=True,
        )
        mm.close()
        return {"query": query, "total": len(results), "results": results}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


# ─── Evaluation ──────────────────────────────────────────────────────────────


class EvalRequest(BaseModel):
    category: str | None = Field(
        None, description="Filter: literature/experiment/bioinfo/mixed/edge"
    )
    difficulty: str | None = Field(None, description="Filter: easy/normal/hard")
    mock: bool = Field(True, description="Use mock responses (offline mode)")
    notes: str = Field("", description="Notes for this run")


@app.post("/api/eval/run")
async def run_eval(req: EvalRequest) -> dict[str, Any]:
    """Run benchmark evaluation and return results."""

@app.get("/api/eval/history")
async def eval_history(last_n: int = 20) -> dict[str, Any]:
    """Get benchmark evaluation history."""

    return {
        "runs": [
            {
                "run_id": r.run_id,
                "timestamp": r.timestamp,
                "mode": r.mode,
                "metrics": r.metrics,
                "case_count": r.case_count,
                "notes": r.notes,
            }
            for r in tracker.runs[-last_n:]
        ],
        "table": tracker.history_table(last_n),
    }


# ─── Run ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "biological_code.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
