"""KEGG pathway and biological system tools."""

from typing import Any
from urllib.parse import quote

import httpx

from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool
from biological_code.utils.cache import cached_tool
from biological_code.utils.http import get_retry_client

KEGG_BASE = "https://rest.kegg.jp"


@bio_tool(
    name="search_kegg_pathway",
    description=(
        "Search KEGG pathway database for biological pathways. "
        "Returns pathway IDs, names, and associated organisms."
    ),
    agent="bioinfo",
)
@cached_tool(ttl=600)
def search_kegg_pathway(query: str, organism: str = "hsa") -> dict[str, Any]:
    """Search KEGG pathways by keyword.

    Args:
        query: Search term (e.g., "apoptosis", "cell cycle").
        organism: KEGG organism code (default: "hsa" for human).

    Returns:
        Dict with matching pathways.
    """
    try:
        with get_retry_client() as client:
            url = f"{KEGG_BASE}/find/pathway/{quote(query)}"
            resp = client.get(url)
            resp.raise_for_status()

            pathways = []
            for line in resp.text.strip().split("\n"):
                if not line.strip():
                    continue
                parts = line.split("\t", 1)
                if len(parts) == 2:
                    pathway_id = parts[0].strip()
                    name = parts[1].strip()
                    if organism and not pathway_id.startswith("map"):
                        if not pathway_id.startswith(organism):
                            continue
                    pathways.append({
                        "pathway_id": pathway_id,
                        "name": name,
                        "url": f"https://www.kegg.jp/pathway/{pathway_id}",
                    })

            return {
                "query": query,
                "organism": organism,
                "total": len(pathways),
                "pathways": pathways[:20],
            }

    except Exception as e:
        raise ToolError("search_kegg_pathway", str(e)) from e


@bio_tool(
    name="get_kegg_pathway_info",
    description="Get detailed information about a specific KEGG pathway by its ID.",
    agent="bioinfo",
)
@cached_tool(ttl=3600)
def get_kegg_pathway_info(pathway_id: str) -> dict[str, Any]:
    """Fetch KEGG pathway details.

    Args:
        pathway_id: KEGG pathway ID (e.g., "hsa04110" for human cell cycle).

    Returns:
        Dict with pathway name, description, genes, and related pathways.
    """
    try:
        with get_retry_client() as client:
            url = f"{KEGG_BASE}/get/{pathway_id}"
            resp = client.get(url)
            resp.raise_for_status()

            sections: dict[str, list[str]] = {}
            current_section = "header"
            current_lines: list[str] = []

            for line in resp.text.split("\n"):
                if line.startswith("///"):
                    break
                if line and line[0] != " " and not line.startswith("  "):
                    if current_lines:
                        sections[current_section] = current_lines
                    current_section = line.split()[0] if line.split() else current_section
                    current_lines = [line]
                else:
                    current_lines.append(line)
            if current_lines:
                sections[current_section] = current_lines

            name = ""
            description = ""
            genes: list[str] = []

            if "NAME" in sections:
                name = sections["NAME"][0].replace("NAME", "").strip()
            if "DESCRIPTION" in sections:
                description = sections["DESCRIPTION"][0].replace("DESCRIPTION", "").strip()
            if "GENE" in sections:
                for gline in sections["GENE"]:
                    cleaned = gline.replace("GENE", "").strip()
                    if cleaned:
                        genes.extend(cleaned.split(";"))

            return {
                "pathway_id": pathway_id,
                "name": name,
                "description": description,
                "gene_count": len(genes),
                "genes": genes[:20],
                "url": f"https://www.kegg.jp/pathway/{pathway_id}",
                "raw_length": len(resp.text),
            }

    except Exception as e:
        raise ToolError("get_kegg_pathway_info", str(e)) from e


@bio_tool(
    name="search_kegg_gene",
    description="Search KEGG for genes by name, symbol, or accession number.",
    agent="bioinfo",
)
@cached_tool(ttl=600)
def search_kegg_gene(query: str, organism: str = "hsa") -> dict[str, Any]:
    """Search KEGG gene database.

    Args:
        query: Gene name or symbol (e.g., "TP53", "BRCA1").
        organism: KEGG organism code (default: "hsa" for human).

    Returns:
        Dict with matching gene entries.
    """
    try:
        with get_retry_client() as client:
            search_term = f"{organism}:{query}" if ":" not in query else query
            url = f"{KEGG_BASE}/find/genes/{quote(search_term)}"
            resp = client.get(url)
            resp.raise_for_status()

            genes = []
            for line in resp.text.strip().split("\n"):
                if not line.strip():
                    continue
                parts = line.split("\t", 1)
                if len(parts) == 2:
                    gene_id = parts[0].strip()
                    definition = parts[1].strip()
                    genes.append({
                        "gene_id": gene_id,
                        "definition": definition,
                        "url": f"https://www.kegg.jp/entry/{gene_id}",
                    })

            return {
                "query": query,
                "organism": organism,
                "total": len(genes),
                "genes": genes[:15],
            }

    except Exception as e:
        raise ToolError("search_kegg_gene", str(e)) from e


@bio_tool(
    name="get_kegg_compound",
    description="Get information about a KEGG compound (metabolite, drug, etc.).",
    agent="bioinfo",
)
@cached_tool(ttl=3600)
def get_kegg_compound(compound_id: str) -> dict[str, Any]:
    """Fetch KEGG compound information.

    Args:
        compound_id: KEGG compound ID (e.g., "C00024" for acetyl-CoA)
                     or compound name.

    Returns:
        Dict with compound name, formula, mass, and pathways.
    """
    try:
        with get_retry_client() as client:
            if not compound_id or not compound_id.startswith("C") or not compound_id[1:].isdigit():
                search_url = f"{KEGG_BASE}/find/compound/{quote(compound_id)}"
                search_resp = client.get(search_url)
                search_resp.raise_for_status()
                first_line = search_resp.text.strip().split("\n")[0] if search_resp.text.strip() else ""
                if "\t" in first_line:
                    compound_id = first_line.split("\t")[0].strip()

            url = f"{KEGG_BASE}/get/{compound_id}"
            resp = client.get(url)
            resp.raise_for_status()

            name = ""
            formula = ""
            exact_mass = ""
            pathways: list[str] = []
            current_section = ""

            for line in resp.text.split("\n"):
                if line.startswith("///"):
                    break
                if line and not line.startswith("  ") and not line.startswith("\t"):
                    current_section = line.split()[0] if line.split() else ""

                if current_section == "NAME" and not name:
                    name = line.replace("NAME", "").strip().rstrip(";")
                elif current_section == "FORMULA" and not formula:
                    formula = line.replace("FORMULA", "").strip()
                elif current_section == "EXACT_MASS" and not exact_mass:
                    exact_mass = line.replace("EXACT_MASS", "").strip()
                elif current_section == "PATHWAY":
                    pw = line.replace("PATHWAY", "").strip()
                    if pw:
                        pathways.append(pw)

            return {
                "compound_id": compound_id,
                "name": name,
                "formula": formula,
                "exact_mass": exact_mass,
                "pathways": pathways[:10],
                "url": f"https://www.kegg.jp/entry/{compound_id}",
            }

    except Exception as e:
        raise ToolError("get_kegg_compound", str(e)) from e
