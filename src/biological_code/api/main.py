"""FastAPI backend for Biological Code."""

from __future__ import annotations

import os
import tempfile
from typing import Any

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from biological_code.agents.router import IntentRouter
from biological_code.tools.ncbi import search_pubmed, fetch_pubmed_abstract
from biological_code.tools.uniprot import search_uniprot
from biological_code.tools.kegg import search_kegg_pathway
from biological_code.tools.blast import blast_search
from biological_code.tools.local.biopython_tools import parse_fasta
from biological_code.tools.pdf_parser import parse_paper_pdf
from biological_code.tools.caj_parser import parse_caj_file

app = FastAPI(
    title="Biological Code API",
    description="AI Copilot for biological researchers",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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


# ═══════════════════════════════════════════════════════════════════════════════
#  STATUS
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/status")
def status() -> dict[str, Any]:
    return {"status": "ok", "version": "1.0.0"}


# ═══════════════════════════════════════════════════════════════════════════════
#  CHAT
# ═══════════════════════════════════════════════════════════════════════════════

class ChatRequest(BaseModel):
    message: str
    history: list[dict[str, str]] | None = None


class ChatResponse(BaseModel):
    response: str
    intent: str | None = None
    tools_used: list[str] | None = None


@app.post("/api/chat")
def chat(req: ChatRequest) -> ChatResponse:
    r = get_router()
    intent, _ = r.classify(req.message)
    response = r.run(req.message)
    return ChatResponse(
        response=response,
        intent=intent,
        tools_used=[],
    )


# ═══════════════════════════════════════════════════════════════════════════════
#  SEARCH
# ═══════════════════════════════════════════════════════════════════════════════

class SearchRequest(BaseModel):
    query: str
    source: str = "PubMed"
    max_results: int = 5


@app.post("/api/search")
def search(req: SearchRequest) -> dict[str, Any]:
    query = req.query.strip()
    if not query:
        return {"error": "Empty query"}

    try:
        if req.source == "PubMed":
            return search_pubmed(query, req.max_results)
        elif req.source == "UniProt":
            return search_uniprot(query, max_results=req.max_results)
        elif req.source == "KEGG":
            return search_kegg_pathway(query)
        elif req.source == "BLAST":
            return blast_search(query, max_targets=req.max_results)
        else:
            return {"error": f"Unknown source: {req.source}"}
    except Exception as e:
        return {"error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
#  PAPER
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/paper/{pmid}")
def get_paper(pmid: str) -> dict[str, Any]:
    try:
        return fetch_pubmed_abstract(pmid.strip())
    except Exception as e:
        return {"error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
#  SEQUENCE
# ═══════════════════════════════════════════════════════════════════════════════

class SequenceRequest(BaseModel):
    sequence: str


@app.post("/api/sequence/analyze")
def analyze_sequence(req: SequenceRequest) -> dict[str, Any]:
    try:
        return parse_fasta(req.sequence)
    except Exception as e:
        return {"error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
#  BLAST
# ═══════════════════════════════════════════════════════════════════════════════

class BlastRequest(BaseModel):
    sequence: str
    program: str = "blastn"
    database: str = "nt"
    max_hits: int = 10


@app.post("/api/blast")
def run_blast(req: BlastRequest) -> dict[str, Any]:
    try:
        return blast_search(
            sequence=req.sequence,
            program=req.program,
            database=req.database,
            max_targets=req.max_hits,
        )
    except Exception as e:
        return {"error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
#  PAPER PARSER
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/api/paper/parse")
async def parse_paper(file: UploadFile = File(...)) -> dict[str, Any]:
    suffix = os.path.splitext(file.filename or "")[1].lower()
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        if suffix == ".caj":
            result = parse_caj_file(tmp_path)
        else:
            result = parse_paper_pdf(tmp_path)

        os.unlink(tmp_path)
        return result
    except Exception as e:
        return {"error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
#  RUN
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "biological_code.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
