"""NCBI Entrez and PubMed tools."""

import time
from typing import Any
from urllib.parse import quote

import httpx

from biological_code.config import get_settings
from biological_code.exceptions import ToolError, ToolRateLimitError, ToolTimeoutError
from biological_code.tools.registry import bio_tool
from biological_code.utils.cache import cached_tool
from biological_code.utils.http import get_retry_client

NCBI_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def _ncbi_common_params() -> str:
    """Build common NCBI E-utilities query parameters (email + API key)."""
    settings = get_settings()
    params = f"&email={settings.ncbi_email}"
    if settings.ncbi_api_key:
        params += f"&api_key={settings.ncbi_api_key}"
    return params


@bio_tool(
    name="search_pubmed",
    description=(
        "Search PubMed database for scientific literature. "
        "Returns article titles, PMIDs, and publication years. "
        "Use MeSH terms for best results."
    ),
    agent="literature",
)
@cached_tool(ttl=300)
def search_pubmed(query: str, max_results: int = 10) -> dict[str, Any]:
    """Search PubMed and return structured results.

    Args:
        query: PubMed search query. Supports Boolean operators (AND, OR, NOT).
        max_results: Maximum number of results to return (1-100).

    Returns:
        Dict with 'total_count', 'query', and 'articles' list.
    """
    max_results = min(max(1, max_results), 100)

    try:
        with get_retry_client() as client:
            # Step 1: Search for IDs
            common = _ncbi_common_params()
            search_url = (
                f"{NCBI_BASE}/esearch.fcgi"
                f"?db=pubmed&term={quote(query)}"
                f"&retmax={max_results}&retmode=json&sort=date"
                f"{common}"
            )
            search_resp = client.get(search_url)
            search_resp.raise_for_status()
            search_data = search_resp.json()

            idlist = search_data.get("esearchresult", {}).get("idlist", [])
            total_count = int(
                search_data.get("esearchresult", {}).get("count", 0)
            )

            if not idlist:
                return {
                    "total_count": total_count,
                    "query": query,
                    "articles": [],
                }

            # Step 2: Fetch summaries
            summary_url = (
                f"{NCBI_BASE}/esummary.fcgi"
                f"?db=pubmed&id={','.join(idlist)}&retmode=json"
                f"{common}"
            )
            summary_resp = client.get(summary_url)
            summary_resp.raise_for_status()
            summary_data = summary_resp.json().get("result", {})

            articles = []
            for pmid in idlist:
                info = summary_data.get(pmid, {})
                articles.append({
                    "pmid": pmid,
                    "title": info.get("title", "N/A"),
                    "authors": [a.get("name", "") for a in info.get("authors", [])][:3],
                    "journal": info.get("fulljournalname", "N/A"),
                    "pub_date": info.get("pubdate", "N/A"),
                    "doi": info.get("elocationid", ""),
                })

            # NCBI rate limit: 3 requests per second without API key
            time.sleep(0.34)

            return {
                "total_count": total_count,
                "query": query,
                "articles": articles,
            }

    except (ToolTimeoutError, ToolRateLimitError):
        raise
    except Exception as e:
        raise ToolError("search_pubmed", str(e)) from e


@bio_tool(
    name="fetch_pubmed_abstract",
    description="Fetch the abstract of a PubMed article by its PMID.",
    agent="literature",
)
@cached_tool(ttl=3600)
def fetch_pubmed_abstract(pmid: str) -> dict[str, Any]:
    """Fetch article abstract from PubMed.

    Args:
        pmid: PubMed ID (e.g., "38123456").

    Returns:
        Dict with 'pmid', 'title', 'abstract', 'authors', 'journal'.
    """
    try:
        with get_retry_client() as client:
            common = _ncbi_common_params()
            url = (
                f"{NCBI_BASE}/efetch.fcgi"
                f"?db=pubmed&id={pmid}&retmode=xml"
                f"{common}"
            )
            resp = client.get(url)
            resp.raise_for_status()

            return _parse_pubmed_xml(resp.text, pmid)

    except (ToolTimeoutError, ToolRateLimitError):
        raise
    except Exception as e:
        raise ToolError("fetch_pubmed_abstract", str(e)) from e


def _parse_pubmed_xml(xml_text: str, pmid: str) -> dict[str, Any]:
    """Parse PubMed XML response into structured data."""
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return {
            "pmid": pmid,
            "error": "Failed to parse XML response",
            "fetch_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        }

    article = root.find(".//PubmedArticle")
    if article is None:
        return {
            "pmid": pmid,
            "error": "No article found in response",
            "fetch_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        }

    medline = article.find("MedlineCitation") or article

    # Title
    title_el = medline.find(".//ArticleTitle")
    title = title_el.text if title_el is not None and title_el.text else "N/A"

    # Abstract
    abstract_parts = []
    for abs_text in medline.findall(".//AbstractText"):
        label = abs_text.get("Label", "")
        full_text = "".join(abs_text.itertext())
        if label:
            abstract_parts.append(f"{label}: {full_text}")
        else:
            abstract_parts.append(full_text)
    abstract = "\n".join(abstract_parts) if abstract_parts else "No abstract available"

    # Authors
    authors = []
    for author in medline.findall(".//Author"):
        last = author.find("LastName")
        fore = author.find("ForeName")
        if last is not None and last.text:
            name = last.text
            if fore is not None and fore.text:
                name = f"{fore.text} {name}"
            authors.append(name)

    # Journal
    journal_el = medline.find(".//Journal/Title")
    journal = journal_el.text if journal_el is not None and journal_el.text else "N/A"

    # Year
    year_el = medline.find(".//PubDate/Year")
    year = year_el.text if year_el is not None and year_el.text else "N/A"

    # DOI
    doi = ""
    for eid in medline.findall(".//ELocationID"):
        if eid.get("EIdType") == "doi":
            doi = eid.text or ""
            break

    # Keywords
    keywords = []
    for kw in medline.findall(".//Keyword"):
        if kw.text:
            keywords.append(kw.text)

    return {
        "pmid": pmid,
        "title": title,
        "abstract": abstract,
        "authors": authors[:10],
        "journal": journal,
        "year": year,
        "doi": doi,
        "keywords": keywords[:10],
        "fetch_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
    }


@bio_tool(
    name="search_nucleotide",
    description="Search NCBI Nucleotide database for gene or sequence records.",
    agent="bioinfo",
)
@cached_tool(ttl=600)
def search_nucleotide(query: str, max_results: int = 5) -> dict[str, Any]:
    """Search NCBI Nucleotide database.

    Args:
        query: Search term (e.g., gene name + organism).
        max_results: Max records to return.

    Returns:
        Dict with matching nucleotide records.
    """
    max_results = min(max(1, max_results), 50)

    try:
        with get_retry_client() as client:
            common = _ncbi_common_params()
            search_url = (
                f"{NCBI_BASE}/esearch.fcgi"
                f"?db=nuccore&term={quote(query)}"
                f"&retmax={max_results}&retmode=json"
                f"{common}"
            )
            resp = client.get(search_url)
            resp.raise_for_status()
            data = resp.json()

            idlist = data.get("esearchresult", {}).get("idlist", [])
            return {
                "query": query,
                "total_count": int(data.get("esearchresult", {}).get("count", 0)),
                "ids": idlist,
                "links": [f"https://www.ncbi.nlm.nih.gov/nuccore/{gid}" for gid in idlist],
            }

    except (ToolTimeoutError, ToolRateLimitError):
        raise
    except Exception as e:
        raise ToolError("search_nucleotide", str(e)) from e
