"""AlphaFold Protein Structure Database tools."""

from typing import Any

from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool
from biological_code.utils.cache import cached_tool
from biological_code.utils.http import get_retry_client

ALPHAFOLD_API = "https://alphafold.ebi.ac.uk/api/prediction"


@bio_tool(
    name="get_alphafold_structure",
    description=(
        "Retrieve AlphaFold predicted protein structure information from EBI. "
        "Returns pLDDT confidence scores and PDB file URL."
    ),
    agent="bioinfo",
)
@cached_tool(ttl=3600)
def get_alphafold_structure(uniprot_id: str) -> dict[str, Any]:
    """Fetch AlphaFold structure prediction for a UniProt ID.

    Args:
        uniprot_id: UniProt accession (e.g., "P04637").

    Returns:
        Dict with structure metadata, pLDDT scores, and download links.
    """
    try:
        with get_retry_client() as client:
            url = f"{ALPHAFOLD_API}/{uniprot_id}"
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()

            if not data:
                return {
                    "uniprot_id": uniprot_id,
                    "found": False,
                    "message": "No AlphaFold prediction found for this UniProt ID.",
                }

            entry = data[0]
            return {
                "uniprot_id": uniprot_id,
                "found": True,
                "uniprot_sequence": entry.get("uniprotSequence", ""),
                "sequence_length": len(entry.get("uniprotSequence", "")),
                "pdb_url": entry.get("pdbUrl", ""),
                "cif_url": entry.get("cifUrl", ""),
                "pae_image_url": entry.get("paeImageUrl", ""),
                "ampld_image_url": entry.get("amPlddtImageUrl", ""),
                "average_plddt": entry.get("amPlddt", 0),
                "confidence_category": _plddt_to_category(entry.get("amPlddt", 0)),
                "alphafold_version": entry.get("latestVersion", "N/A"),
            }

    except Exception as e:
        raise ToolError("get_alphafold_structure", str(e)) from e


def _plddt_to_category(plddt: float) -> str:
    """Convert pLDDT score to confidence category."""
    if plddt >= 90:
        return "Very high (pLDDT > 90)"
    if plddt >= 70:
        return "Confident (90 > pLDDT > 70)"
    if plddt >= 50:
        return "Low (70 > pLDDT > 50)"
    return "Very low (pLDDT < 50)"


@bio_tool(
    name="search_alphafold",
    description="Search AlphaFold database by UniProt accession or protein name.",
    agent="bioinfo",
)
@cached_tool(ttl=600)
def search_alphafold(query: str) -> dict[str, Any]:
    """Check if AlphaFold prediction exists.

    Args:
        query: UniProt accession or protein name.

    Returns:
        Quick lookup result.
    """
    if len(query) <= 10 and query[0].isalpha():
        return get_alphafold_structure(query)

    return {
        "query": query,
        "note": "Please provide a UniProt accession (e.g., P04637) for structure lookup.",
        "uniprot_search_url": f"https://www.uniprot.org/uniprotkb?query={query}",
    }
