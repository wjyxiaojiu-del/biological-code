"""NCBI BLAST sequence alignment tools.

Uses the NCBI BLAST API to run sequence similarity searches against
nucleotide (blastn) and protein (blastp) databases.
"""

import time
from typing import Any

from biological_code.config import get_settings
from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool
from biological_code.utils.cache import get_cache
from biological_code.utils.http import get_retry_client

BLAST_API = "https://blast.ncbi.nlm.nih.gov/blast/Blast.cgi"
POLL_INTERVAL = 5  # seconds between status checks
MAX_POLL_TIME = 120  # max seconds to wait for results


def _blast_common_params() -> dict[str, str]:
    """Build common BLAST API parameters."""
    settings = get_settings()
    params: dict[str, str] = {}
    if settings.ncbi_email:
        params["EMAIL"] = settings.ncbi_email
    if settings.ncbi_api_key:
        params["API_KEY"] = settings.ncbi_api_key
    return params


def _submit_blast(
    program: str,
    database: str,
    sequence: str,
    expect: float = 10,
    word_size: int | None = None,
    max_targets: int = 10,
) -> str:
    """Submit a BLAST search and return the RID (Request ID)."""
    params = {
        "CMD": "Put",
        "PROGRAM": program,
        "DATABASE": database,
        "QUERY": sequence,
        "EXPECT": str(expect),
        "FORMAT_TYPE": "JSON2",
        "HITLIST_SIZE": str(max_targets),
    }
    if word_size:
        params["WORD_SIZE"] = str(word_size)
    params.update(_blast_common_params())

    with get_retry_client(timeout=30) as client:
        resp = client.post(BLAST_API, data=params)
        resp.raise_for_status()

    # Parse RID from response
    text = resp.text
    # NCBI sometimes returns HTML (login page, error page) instead of plain text
    if "<html" in text.lower() or "<!doctype" in text.lower():
        raise ToolError(
            "blast_search",
            "NCBI returned HTML instead of BLAST response. "
            "NCBI may require API key or have rate-limited this IP.",
        )

    for line in text.split("\n"):
        if "RID" in line and "=" in line:
            rid = line.split("=")[1].strip()
            # Reject obviously invalid RIDs (HTML fragments, etc.)
            if rid and not rid.startswith("<") and len(rid) < 50:
                return rid

    raise ToolError("blast_search", "Failed to get RID from BLAST submission")


def _poll_blast(rid: str) -> dict[str, Any]:
    """Poll BLAST until results are ready or timeout."""
    params = {
        "CMD": "Get",
        "FORMAT_OBJECT": "SearchInfo",
        "RID": rid,
    }
    params.update(_blast_common_params())

    start = time.time()
    with get_retry_client(timeout=30) as client:
        while time.time() - start < MAX_POLL_TIME:
            resp = client.get(BLAST_API, params=params)
            resp.raise_for_status()
            text = resp.text

            if "Status=WAITING" in text or "Status=QUEUED" in text:
                time.sleep(POLL_INTERVAL)
                continue

            if "Status=FAILED" in text:
                raise ToolError("blast_search", f"BLAST search failed (RID: {rid})")

            if "Status=UNKNOWN" in text:
                raise ToolError(
                    "blast_search",
                    f"BLAST search expired or unknown (RID: {rid})",
                )

            if "Status=READY" in text:
                return {"rid": rid, "status": "ready"}

            # If no explicit status, might be ready
            if "ThereAreHits" in text:
                return {"rid": rid, "status": "ready"}

            time.sleep(POLL_INTERVAL)

    raise ToolError("blast_search", f"BLAST timed out after {MAX_POLL_TIME}s (RID: {rid})")


def _fetch_blast_results(rid: str) -> dict[str, Any]:
    """Fetch BLAST results in JSON2 format. Caches by RID."""
    cache = get_cache()
    cached = cache.get("blast_fetch", {"rid": rid}, namespace="blast_rid")
    if cached is not None:
        return cached  # type: ignore[no-any-return]

    params = {
        "CMD": "Get",
        "FORMAT_TYPE": "JSON2",
        "RID": rid,
    }
    params.update(_blast_common_params())

    with get_retry_client(timeout=60, service="blast") as client:
        resp = client.get(BLAST_API, params=params)
        resp.raise_for_status()
        result: dict[str, Any] = resp.json()

    # Cache RID results for 1 hour
    cache.set("blast_fetch", {"rid": rid}, result, ttl=3600, namespace="blast_rid")
    return result


def _parse_blast_json2(data: dict[str, Any]) -> dict[str, Any]:
    """Parse BLAST JSON2 results into a clean structure."""
    try:
        report = data.get("BlastOutput2", [{}])[0].get("report", {})
    except (IndexError, KeyError):
        return {"error": "Failed to parse BLAST results", "raw_keys": list(data.keys())}

    query_info = report.get("results", {}).get("search", {})
    query_id = query_info.get("query_id", "unknown")
    query_len = query_info.get("query_len", 0)

    hits = []
    for hit in query_info.get("hits", []):
        hsps = hit.get("hsps", [])
        if not hsps:
            continue

        best_hsp = hsps[0]
        hit_def = hit.get("description", [{}])
        hit_title = hit_def[0].get("title", "N/A") if hit_def else "N/A"
        hit_accession = hit_def[0].get("accession", "N/A") if hit_def else "N/A"

        hits.append({
            "title": hit_title[:200],
            "accession": hit_accession,
            "score": best_hsp.get("score", 0),
            "evalue": best_hsp.get("evalue", 0),
            "identity": round(
                best_hsp.get("identity", 0) / max(best_hsp.get("align_len", 1), 1) * 100, 1
            ),
            "alignment_length": best_hsp.get("align_len", 0),
            "query_from": best_hsp.get("query_from", 0),
            "query_to": best_hsp.get("query_to", 0),
            "hit_from": best_hsp.get("hit_from", 0),
            "hit_to": best_hsp.get("hit_to", 0),
        })

    # Sort by e-value
    hits.sort(key=lambda x: x.get("evalue", float("inf")))

    return {
        "query_id": query_id,
        "query_length": query_len,
        "hits_found": len(hits),
        "hits": hits[:20],
    }


@bio_tool(
    name="blast_search",
    description=(
        "Run a BLAST sequence similarity search against NCBI databases. "
        "Supports blastn (nucleotide vs nucleotide) and blastp (protein vs protein). "
        "Returns matching sequences with E-values, identity scores, and alignments."
    ),
    agent="bioinfo",
)
def blast_search(
    sequence: str,
    program: str = "blastn",
    database: str = "nt",
    max_targets: int = 10,
    evalue: float = 10,
) -> dict[str, Any]:
    """Run a BLAST search at NCBI.

    Args:
        sequence: Query sequence (DNA, RNA, or protein in FASTA or raw format).
        program: BLAST program — "blastn" for nucleotide, "blastp" for protein.
        database: Target database — "nt" (nucleotide), "nr" (protein),
                  "refseq_rna", "refseq_protein", etc.
        max_targets: Maximum number of hits to return (1-50).
        evalue: E-value threshold (default: 10).

    Returns:
        Dict with query info and list of hits (title, accession, score, evalue, identity).
    """
    # Clean sequence
    seq = sequence.strip()
    lines = seq.split("\n")
    if lines[0].startswith(">"):
        seq = "\n".join(lines[1:])
    seq = seq.replace(" ", "").replace("\n", "").upper()

    if len(seq) < 10:
        raise ToolError("blast_search", "Sequence too short (minimum 10 residues)")

    max_targets = min(max(1, max_targets), 50)

    # Validate program/database combo
    if program == "blastn" and database == "nr":
        database = "nt"
    elif program == "blastp" and database == "nt":
        database = "nr"

    try:
        # Submit search
        rid = _submit_blast(
            program=program,
            database=database,
            sequence=seq,
            expect=evalue,
            max_targets=max_targets,
        )

        # Poll for completion
        _poll_blast(rid)

        # Fetch results
        raw_results = _fetch_blast_results(rid)
        parsed = _parse_blast_json2(raw_results)
        parsed["rid"] = rid
        parsed["program"] = program
        parsed["database"] = database
        return parsed

    except ToolError:
        raise
    except Exception as e:
        raise ToolError("blast_search", str(e)) from e


@bio_tool(
    name="quick_blast",
    description=(
        "Quick BLAST search that returns only top hits with key stats. "
        "Faster than full blast_search for quick identification."
    ),
    agent="bioinfo",
)
def quick_blast(
    sequence: str,
    program: str = "blastn",
    database: str = "nt",
) -> dict[str, Any]:
    """Run a quick BLAST and return simplified results.

    Args:
        sequence: Query sequence.
        program: "blastn" or "blastp".
        database: Target database.

    Returns:
        Simplified dict with top 5 hits.
    """
    result = blast_search(
        sequence=sequence,
        program=program,
        database=database,
        max_targets=5,
    )

    # Simplify output
    simple_hits = []
    for hit in result.get("hits", [])[:5]:
        simple_hits.append({
            "title": hit["title"][:120],
            "accession": hit["accession"],
            "evalue": hit["evalue"],
            "identity_pct": hit["identity"],
        })

    return {
        "query_id": result.get("query_id", ""),
        "hits": simple_hits,
        "total_hits": result.get("hits_found", 0),
    }
