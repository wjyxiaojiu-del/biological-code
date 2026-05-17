"""PDF literature parsing tools with high-precision section detection.

Extracts structured information from scientific paper PDFs:
title, abstract, methods, results, conclusion, references, keywords, DOI, PMID.
Supports both English and Chinese academic papers.
"""

import re
from pathlib import Path
from typing import Any

from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool

# Try importing PDF libraries (optional dependency)
try:
    import pypdf
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


def _check_pdf_available() -> None:
    """Raise if PDF dependencies are missing."""
    if not PDF_AVAILABLE:
        raise ToolError(
            "pdf_parser",
            "PDF support not installed. Run: pip install pypdf",
        )


# ─── Section Detection ───

# Section header patterns (English + Chinese)
_SECTION_PATTERNS: list[tuple[str, str]] = [
    # Abstract
    (r"(?i)^[\s#]*(?:ABSTRACT|摘\s*要)\s*$", "abstract"),
    # Introduction
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:INTRODUCTION|引\s*言|前\s*言|研究背景|绪\s*论)\s*$", "introduction"),
    # Methods — covers English + Chinese variants
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:(?:MATERIALS?\s+(?:AND\s+)?)?METHODS?|实验(?:材料与)?方法|研究方法|EXPERIMENTAL|Methodology|材料与方法|材料和方法|方\s*法)\s*$", "methods"),
    # Results
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:RESULTS?|实验结果|结\s*果|FINDINGS?)\s*$", "results"),
    # Discussion
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:DISCUSSION|讨\s*论)\s*$", "discussion"),
    # Conclusion
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:CONCLUSIONS?|结\s*论|Concluding|总\s*结)\s*$", "conclusion"),
    # References
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:REFERENCES?|参考文献|Bibliography|Literature\s+Cited)\s*$", "references"),
    # Acknowledgments
    (r"(?i)^[\s#]*(?:ACKNOWLEDGMENTS?|ACKNOWLEDGEMENTS?|致\s*谢)\s*$", "acknowledgments"),
]


def _detect_sections(text: str) -> dict[str, str]:
    """Detect common paper sections with high precision.

    Supports both English and Chinese academic papers.
    Handles numbered sections (e.g., "1. Introduction") and
    mixed-format headers.

    Returns:
        Dict mapping section name to content text.
    """
    lines = text.split("\n")
    sections: dict[str, list[str]] = {}
    current_section = "preamble"
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            current_lines.append("")
            continue

        # Check each section pattern
        matched = False
        for pattern, section_name in _SECTION_PATTERNS:
            if re.match(pattern, stripped) and len(stripped) < 80:
                # Avoid matching "Abstract" inside a sentence
                # The match should be at the start and relatively short
                if current_lines:
                    sections[current_section] = current_lines
                current_section = section_name
                current_lines = []
                matched = True
                break

        if not matched:
            current_lines.append(line)

    # Save last section
    if current_lines:
        sections[current_section] = current_lines

    # Join lines and clean up
    result = {}
    for name, content_lines in sections.items():
        content = "\n".join(content_lines).strip()
        if not content:
            continue
        # Remove excessive blank lines
        content = re.sub(r"\n{3,}", "\n\n", content)
        if content:
            result[name] = content

    return result


# ─── Metadata Extraction ───

def _extract_metadata(pdf_path: str) -> dict[str, Any]:
    """Extract PDF metadata from file properties."""
    _check_pdf_available()
    reader = pypdf.PdfReader(str(Path(pdf_path)))
    meta = reader.metadata or {}
    return {
        "title": str(meta.get("/Title", "")).strip(),
        "author": str(meta.get("/Author", "")).strip(),
        "subject": str(meta.get("/Subject", "")).strip(),
        "creator": str(meta.get("/Creator", "")).strip(),
        "producer": str(meta.get("/Producer", "")).strip(),
        "page_count": len(reader.pages),
    }


def _extract_title(text: str, metadata: dict[str, Any]) -> str:
    """Extract paper title from text or metadata.

    Strategy:
    1. Use PDF metadata title if available and reasonable
    2. Look for the first substantial line (likely the title)
    3. Handle Chinese papers with both Chinese and English titles
    """
    # Check metadata first
    meta_title = metadata.get("title", "")
    if meta_title and 10 < len(meta_title) < 300:
        # Avoid generic titles from PDF generators
        if not any(kw in meta_title.lower() for kw in ["microsoft", "word", "latex", "wps"]):
            return meta_title

    # Scan first 30 lines for the title
    lines = text.split("\n")[:30]
    candidates = []

    for line in lines:
        line = line.strip()
        if not line or len(line) < 5:
            continue

        # Skip common noise
        if re.match(r"(?i)^(www\.|http|doi:|ISSN|©|journal of|vol\.|page)", line):
            continue
        if re.match(r"^\d+$", line):
            continue

        # Title candidates: 10-300 chars, not all uppercase (unless short)
        if 10 < len(line) < 300:
            # Score the candidate
            score = 0
            # Prefer lines with title-like characteristics
            if line[0].isupper() or ord(line[0]) > 0x4E00:  # Starts with uppercase or CJK
                score += 2
            if not line.endswith("."):  # Titles rarely end with period
                score += 1
            if len(line) > 20:
                score += 1
            # Penalize lines that look like headers/footers
            if re.match(r"(?i)^(page|pp\.|fig|table|vol)", line):
                score -= 5

            candidates.append((score, line))

    if candidates:
        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0][1]

    return ""


def _extract_doi(text: str) -> str:
    """Extract DOI from paper text."""
    # Common DOI patterns
    patterns = [
        r"(?:DOI|doi)[\s:：]*((?:10\.\d{4,}/[^\s,;\"'<>]+))",
        r"(?:https?://)?(?:dx\.)?doi\.org/(10\.\d{4,}/[^\s,;\"'<>]+)",
        r"(?:10\.\d{4,}/[^\s,;\"'<>]{5,})",  # Raw DOI
    ]

    for pattern in patterns:
        match = re.search(pattern, text[:8000])
        if match:
            doi = match.group(1) if match.lastindex else match.group(0)
            # Clean trailing punctuation
            doi = doi.rstrip(".,;:)")
            return doi

    return ""


def _extract_pmid(text: str) -> str:
    """Extract PubMed ID from paper text."""
    patterns = [
        r"(?:PMID|pmid)[\s:：]*(\d{6,9})",
        r"pubmed\.(?:ncbi\.)?nlm\.nih\.gov/?(\d{6,9})",
        r"(?:PubMed\s*(?:ID)?)[\s:：]*(\d{6,9})",
    ]

    for pattern in patterns:
        match = re.search(pattern, text[:10000])
        if match:
            return match.group(1)

    return ""


def _extract_keywords(text: str) -> list[str]:
    """Extract keywords from paper text.

    Handles:
    - English: "Keywords: word1, word2; word3"
    - Chinese: "关键词：词1；词2；词3"
    """
    keywords = []

    # English keywords
    en_patterns = [
        r"(?:Keywords?|Key\s*words?)[\s:：]+([^\n]{10,300})",
        r"(?:Index\s*terms?)[\s:：]+([^\n]{10,300})",
    ]
    for pattern in en_patterns:
        match = re.search(pattern, text[:8000], re.IGNORECASE)
        if match:
            kws = re.split(r"[;,，；]", match.group(1))
            keywords.extend(kw.strip() for kw in kws if kw.strip())

    # Chinese keywords
    cn_match = re.search(r"关键词[\s:：]+([^\n]{5,300})", text[:8000])
    if cn_match:
        kws = re.split(r"[;；,，]", cn_match.group(1))
        keywords.extend(kw.strip() for kw in kws if kw.strip())

    # Deduplicate
    seen = set()
    unique = []
    for kw in keywords:
        kw_clean = kw.strip().strip(".")
        if kw_clean.lower() not in seen and len(kw_clean) > 1:
            seen.add(kw_clean.lower())
            unique.append(kw_clean)

    return unique[:15]


def _extract_references(text: str) -> list[dict[str, str]]:
    """Parse references section into structured entries.

    Handles numbered references like:
    [1] Author. Title. Journal, Year, Vol: Pages.
    1. Author. Title. Journal, Year.
    """
    refs = []

    # Split by reference numbers
    # Match patterns: [1], 1., 1)
    ref_pattern = re.compile(
        r"(?:^|\n)\s*(?:\[(\d+)\]|(\d+)[.)])\s+(.+?)(?=(?:\n\s*(?:\[\d+\]|\d+[.)])\s)|\Z)",
        re.DOTALL,
    )

    for match in ref_pattern.finditer(text):
        num = match.group(1) or match.group(2)
        content = match.group(3).strip()
        # Clean up whitespace
        content = re.sub(r"\s+", " ", content)
        if content:
            refs.append({
                "number": num,
                "text": content[:500],
            })

    return refs[:50]


# ─── Text Extraction ───

def _extract_text_from_pdf(pdf_path: str, max_pages: int = 50) -> str:
    """Extract raw text from a PDF file.

    Handles page-by-page extraction with blank page skipping.
    """
    _check_pdf_available()
    path = Path(pdf_path)
    if not path.exists():
        raise ToolError("pdf_parser", f"File not found: {pdf_path}")

    reader = pypdf.PdfReader(str(path))
    pages = reader.pages[:max_pages]
    text_parts = []
    for page in pages:
        page_text = page.extract_text()
        if page_text and page_text.strip():
            text_parts.append(page_text)
    return "\n\n".join(text_parts)


def _clean_extracted_text(text: str) -> str:
    """Clean up common noise in PDF-extracted text.

    Removes page numbers, running headers/footers, and
    normalizes whitespace.
    """
    lines = text.split("\n")
    cleaned = []

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Skip standalone page numbers (only if surrounded by blank lines — likely footer/header)
        if re.match(r"^\d{1,3}$", stripped):
            prev_blank = i == 0 or not lines[i - 1].strip()
            next_blank = i == len(lines) - 1 or not lines[i + 1].strip()
            if prev_blank and next_blank:
                continue

        # Skip common footer patterns
        if re.match(r"(?i)^(page\s+\d+|pp?\.\s*\d+|\d+\s*/\s*\d+)", stripped):
            continue

        # Skip copyright lines
        if re.match(r"(?i)^(©|copyright|all rights reserved)", stripped):
            continue

        # Skip ISSN/DOI-only lines
        if re.match(r"(?i)^(ISSN|DOI)\s*:", stripped) and len(stripped) < 50:
            continue

        cleaned.append(line)

    result = "\n".join(cleaned)
    # Normalize multiple blank lines
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result


# ─── Main API ───

@bio_tool(
    name="parse_paper_pdf",
    description=(
        "Parse a scientific paper PDF with high precision. Extracts title, authors, "
        "DOI, PMID, keywords, abstract, methods, results, conclusion, and structured references. "
        "Supports both English and Chinese academic papers."
    ),
    agent="literature",
)
def parse_paper_pdf(pdf_path: str, max_pages: int = 50) -> dict[str, Any]:
    """Parse a PDF paper into structured sections.

    Args:
        pdf_path: Local path to the PDF file.
        max_pages: Maximum pages to process (default: 50).

    Returns:
        Dict with extracted text sections, metadata, DOI, PMID, keywords, and references.
    """
    _check_pdf_available()

    raw_text = _extract_text_from_pdf(pdf_path, max_pages)
    if not raw_text.strip():
        return {
            "error": "Could not extract text from PDF (may be scanned/image-based).",
            "path": pdf_path,
        }

    # Clean noise
    raw_text = _clean_extracted_text(raw_text)

    # Extract metadata
    metadata = _extract_metadata(pdf_path)
    sections = _detect_sections(raw_text)

    # Extract structured fields
    title = _extract_title(raw_text, metadata)
    doi = _extract_doi(raw_text)
    pmid = _extract_pmid(raw_text)
    keywords = _extract_keywords(raw_text)

    # Parse references into structured format
    ref_text = sections.get("references", "")
    references = _extract_references(ref_text) if ref_text else []

    return {
        "path": pdf_path,
        "title": title or metadata.get("title", ""),
        "author": metadata.get("author", ""),
        "doi": doi,
        "pmid": pmid,
        "keywords": keywords,
        "page_count": metadata.get("page_count", 0),
        "sections_found": list(sections.keys()),
        "abstract": sections.get("abstract", ""),
        "introduction": sections.get("introduction", "")[:2000],
        "methods": sections.get("methods", "")[:3000],
        "results": sections.get("results", "")[:3000],
        "discussion": sections.get("discussion", "")[:2000],
        "conclusion": sections.get("conclusion", "")[:2000],
        "references_count": len(references),
        "references": references[:30],
        "total_chars": len(raw_text),
    }


@bio_tool(
    name="extract_pdf_text",
    description="Extract raw text from a PDF file (for further analysis).",
    agent="literature",
)
def extract_pdf_text(pdf_path: str, max_pages: int = 50) -> dict[str, Any]:
    """Extract raw text from a PDF.

    Args:
        pdf_path: Local path to the PDF file.
        max_pages: Maximum pages to read.

    Returns:
        Dict with full extracted text and page count.
    """
    _check_pdf_available()

    text = _extract_text_from_pdf(pdf_path, max_pages)
    text = _clean_extracted_text(text)
    metadata = _extract_metadata(pdf_path)

    return {
        "path": pdf_path,
        "title": metadata.get("title", ""),
        "page_count": metadata.get("page_count", 0),
        "text_length": len(text),
        "text": text[:8000],
    }


@bio_tool(
    name="summarize_paper_pdf",
    description="Parse a scientific paper PDF and prepare it for AI summarization.",
    agent="literature",
)
def summarize_paper_pdf(pdf_path: str, max_pages: int = 20) -> dict[str, Any]:
    """Parse a PDF and prepare structured content for LLM summarization.

    Args:
        pdf_path: Local path to the PDF file.
        max_pages: Maximum pages to process.

    Returns:
        Dict with paper sections formatted for summarization.
    """
    _check_pdf_available()

    raw_text = _extract_text_from_pdf(pdf_path, max_pages)
    if not raw_text.strip():
        return {
            "error": "Could not extract text from PDF.",
            "path": pdf_path,
        }

    raw_text = _clean_extracted_text(raw_text)
    sections = _detect_sections(raw_text)
    metadata = _extract_metadata(pdf_path)

    summary_input = {
        "source": "local PDF",
        "path": pdf_path,
        "title": _extract_title(raw_text, metadata) or metadata.get("title", "Unknown"),
        "author": metadata.get("author", "Unknown"),
        "doi": _extract_doi(raw_text),
        "keywords": _extract_keywords(raw_text),
        "page_count": metadata.get("page_count", 0),
    }

    for section_name in ["abstract", "introduction", "methods", "results", "conclusion"]:
        content = sections.get(section_name, "")
        if content:
            summary_input[section_name] = content[:2000]

    return summary_input
