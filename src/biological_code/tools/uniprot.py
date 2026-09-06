"""UniProt protein database tools."""

from typing import Any
from urllib.parse import quote

from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool
from biological_code.utils.cache import cached_tool
from biological_code.utils.http import get_retry_client

UNIPROT_BASE = "https://rest.uniprot.org/uniprotkb"
SEARCH_BASE = "https://rest.uniprot.org/uniprotkb/search"


@bio_tool(
    name="search_uniprot",
    description=(
        "Search UniProt protein database by gene name, protein name, or keyword. "
        "Returns matching protein entries with accession numbers."
    ),
    agent="bioinfo",
)
@cached_tool(ttl=3600)
def search_uniprot(query: str, organism: str = "human", max_results: int = 5) -> dict[str, Any]:
    """Search UniProt for protein entries.

    Args:
        query: Gene name, protein name, or keyword (e.g., "TP53").
        organism: Organism filter (default: human).
        max_results: Maximum results (1-50).

    Returns:
        Dict with matching proteins including accession, name, and function.
    """
    max_results = min(max(1, max_results), 50)
    # Map common organism names to NCBI taxon IDs
    org_map = {"human": "9606", "mouse": "10090", "rat": "10116", "yeast": "559292"}
    org_id = org_map.get(organism.lower(), organism)
    search_query = f"({query}) AND (organism_id:{org_id})"

    try:
        with get_retry_client() as client:
            url = (
                f"{SEARCH_BASE}?query={quote(search_query)}"
                f"&fields=accession,protein_name,gene_names,organism_name,length"
                f"&size={max_results}&format=json"
            )
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()

            results = []
            for entry in data.get("results", []):
                prot_desc = entry.get("proteinDescription", {})
                full_name = prot_desc.get("recommendedName", {})
                protein_name = full_name.get("fullName", {}).get("value", "N/A")
                gene_names = [
                    g["geneName"]["value"]
                    for g in entry.get("genes", [])
                    if "geneName" in g
                ]
                acc = entry.get("primaryAccession", "N/A")
                results.append({
                    "accession": acc,
                    "protein_name": protein_name,
                    "gene_names": gene_names,
                    "organism": entry.get("organism", {}).get("scientificName", "N/A"),
                    "length": entry.get("sequence", {}).get("length", 0),
                    "url": f"https://www.uniprot.org/uniprotkb/{acc}",
                })

            return {
                "query": query,
                "organism": organism,
                "total": len(results),
                "proteins": results,
            }

    except Exception as e:
        raise ToolError("search_uniprot", str(e)) from e


@bio_tool(
    name="fetch_uniprot_entry",
    description="Fetch detailed information for a UniProt protein by accession number.",
    agent="bioinfo",
)
@cached_tool(ttl=86400)
def fetch_uniprot_entry(accession: str) -> dict[str, Any]:
    """Fetch full UniProt entry details.

    Args:
        accession: UniProt accession (e.g., "P04637" for TP53).

    Returns:
        Dict with sequence, function, GO terms, and structural info.
    """
    try:
        with get_retry_client() as client:
            url = f"{UNIPROT_BASE}/{accession}.json"
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()

            # Extract GO terms
            go_terms = []
            for ref in data.get("uniProtKBCrossReferences", []):
                if ref.get("database") == "GO":
                    go_terms.append({
                        "id": ref.get("id"),
                        "term": ref.get("properties", [{}])[0].get("value", ""),
                    })

            prot_desc = data.get("proteinDescription", {})
            full_name = prot_desc.get("recommendedName", {})
            protein_name = full_name.get("fullName", {}).get("value", "N/A")
            gene_names = [
                g["geneName"]["value"]
                for g in data.get("genes", [])
                if "geneName" in g
            ]
            return {
                "accession": data.get("primaryAccession", accession),
                "protein_name": protein_name,
                "gene_names": gene_names,
                "sequence": data.get("sequence", {}).get("sequence", ""),
                "sequence_length": data.get("sequence", {}).get("length", 0),
                "organism": data.get("organism", {}).get("scientificName", "N/A"),
                "function": [
                    c.get("texts", [{}])[0].get("value", "")
                    for c in data.get("comments", [])
                    if c.get("commentType") == "FUNCTION" and c.get("texts")
                ],
                "go_terms": go_terms[:10],
                "url": f"https://www.uniprot.org/uniprotkb/{accession}",
            }

    except Exception as e:
        raise ToolError("fetch_uniprot_entry", str(e)) from e
