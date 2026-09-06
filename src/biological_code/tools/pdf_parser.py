"""PDF literature parsing with MinerU + LLM intelligent extraction.

MinerU handles complex layouts (two-column, tables, equations, figures).
LLM extracts structured data (title, authors, methods, key findings).
pypdf is the fallback when MinerU is unavailable.
"""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any

from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool

# ─── PDF library availability ─────────────────────────────────────────────

try:
    from mineru.cli.common import do_parse as mineru_parse

    MINERU_AVAILABLE = True
except ImportError:
    MINERU_AVAILABLE = False

try:
    import pypdf

    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False


def _check_pdf_available() -> None:
    if not MINERU_AVAILABLE and not PYPDF_AVAILABLE:
        raise ToolError(
            "pdf_parser",
            "No PDF library installed. Run: pip install mineru  (or pip install pypdf)",
        )


# ─── MinerU extraction ───────────────────────────────────────────────────


def _extract_with_mineru(
    pdf_path: str,
    lang: str = "en",
    start_page: int = 0,
    end_page: int | None = None,
) -> dict[str, Any]:
    """Extract structured content using MinerU.

    Returns:
        Dict with 'markdown', 'content_list', 'tables', 'figures',
        'equations', 'pages'.
    """
    path = Path(pdf_path)
    if not path.exists():
        raise ToolError("pdf_parser", f"File not found: {pdf_path}")

    pdf_bytes = path.read_bytes()
    pdf_name = path.stem

    with tempfile.TemporaryDirectory(prefix="mineru_") as tmp_dir:
        try:
            mineru_parse(
                output_dir=tmp_dir,
                pdf_file_names=[pdf_name],
                pdf_bytes_list=[pdf_bytes],
                p_lang_list=[lang],
                backend="pipeline",
                parse_method="auto",
                formula_enable=True,
                table_enable=True,
                f_draw_layout_bbox=False,
                f_draw_span_bbox=False,
                f_dump_md=True,
                f_dump_middle_json=True,
                f_dump_model_output=False,
                f_dump_orig_pdf=False,
                f_dump_content_list=True,
                f_make_md_mode="mm_markdown",
                start_page_id=start_page,
                end_page_id=end_page,
                image_analysis=False,
            )
        except Exception as e:
            raise ToolError("pdf_parser", f"MinerU extraction failed: {e}") from e

        # Read outputs
        output_dir = Path(tmp_dir) / pdf_name
        result: dict[str, Any] = {
            "markdown": "",
            "content_list": [],
            "tables": [],
            "figures": [],
            "equations": [],
            "page_count": 0,
        }

        # Read markdown
        md_path = output_dir / "auto" / f"{pdf_name}.md"
        if md_path.exists():
            result["markdown"] = md_path.read_text(encoding="utf-8")

        # Read content list (structured blocks)
        cl_path = output_dir / "auto" / f"{pdf_name}_content_list.json"
        if cl_path.exists():
            try:
                content_list = json.loads(cl_path.read_text(encoding="utf-8"))
                result["content_list"] = content_list
                result["page_count"] = _count_pages(content_list)
                result["tables"] = _extract_tables(content_list)
                result["figures"] = _extract_figures(content_list)
                result["equations"] = _extract_equations(content_list)
            except (json.JSONDecodeError, KeyError):
                pass

        # Read middle JSON for additional metadata
        mid_path = output_dir / "auto" / f"{pdf_name}_middle.json"
        if mid_path.exists():
            try:
                mid = json.loads(mid_path.read_text(encoding="utf-8"))
                if "pdf_info" in mid:
                    result["page_count"] = len(mid["pdf_info"])
            except (json.JSONDecodeError, KeyError):
                pass

        return result


def _count_pages(content_list: list[dict]) -> int:
    """Count unique pages from content list."""
    pages: set[int] = set()
    for block in content_list:
        page_idx = block.get("page_idx", block.get("page", -1))
        if page_idx >= 0:
            pages.add(page_idx)
    return len(pages) if pages else 0


def _extract_tables(content_list: list[dict]) -> list[dict[str, Any]]:
    """Extract table blocks from content list."""
    tables = []
    for block in content_list:
        btype = block.get("type", "")
        if btype in ("table", "table_body"):
            tables.append({
                "text": block.get("text", ""),
                "page": block.get("page_idx", 0),
                "bbox": block.get("bbox", []),
            })
    return tables


def _extract_figures(content_list: list[dict]) -> list[dict[str, Any]]:
    """Extract figure blocks from content list."""
    figures = []
    for block in content_list:
        btype = block.get("type", "")
        if "image" in btype or "figure" in btype:
            figures.append({
                "caption": block.get("text", ""),
                "page": block.get("page_idx", 0),
                "bbox": block.get("bbox", []),
            })
    return figures


def _extract_equations(content_list: list[dict]) -> list[str]:
    """Extract equation blocks from content list."""
    equations = []
    for block in content_list:
        btype = block.get("type", "")
        if "equation" in btype or "formula" in btype:
            eq = block.get("text", "").strip()
            if eq:
                equations.append(eq)
    return equations


# ─── pypdf fallback ───────────────────────────────────────────────────────


def _extract_with_pypdf(pdf_path: str, max_pages: int = 50) -> dict[str, Any]:
    """Fallback extraction using pypdf."""
    if not PYPDF_AVAILABLE:
        raise ToolError("pdf_parser", "pypdf not installed")

    reader = pypdf.PdfReader(str(Path(pdf_path)))
    pages = reader.pages[:max_pages]
    text_parts = []
    for page in pages:
        page_text = page.extract_text()
        if page_text and page_text.strip():
            text_parts.append(page_text)

    raw_text = "\n\n".join(text_parts)
    raw_text = _clean_text(raw_text)

    return {
        "markdown": raw_text,
        "content_list": [],
        "tables": [],
        "figures": [],
        "equations": [],
        "page_count": len(reader.pages),
    }


# ─── Text cleaning ────────────────────────────────────────────────────────


def _clean_text(text: str) -> str:
    """Clean extracted text noise."""
    lines = text.split("\n")
    cleaned = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        # Skip standalone page numbers
        if re.match(r"^\d{1,3}$", stripped):
            prev_blank = i == 0 or not lines[i - 1].strip()
            next_blank = i == len(lines) - 1 or not lines[i + 1].strip()
            if prev_blank and next_blank:
                continue
        # Skip footers
        if re.match(r"(?i)^(page\s+\d+|pp?\.\s*\d+|\d+\s*/\s*\d+)", stripped):
            continue
        # Skip copyright
        if re.match(r"(?i)^(©|copyright|all rights reserved)", stripped):
            continue
        cleaned.append(line)
    result = "\n".join(cleaned)
    return re.sub(r"\n{3,}", "\n\n", result)


# ─── Section detection (IMRaD) ────────────────────────────────────────────


_SECTION_PATTERNS: list[tuple[str, str]] = [
    (r"(?i)^[\s#]*(?:ABSTRACT|摘\s*要)\s*$", "abstract"),
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:INTRODUCTION|引\s*言|前\s*言|绪\s*论)\s*$", "introduction"),
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:(?:MATERIALS?\s+(?:AND\s+)?)?METHODS?"
     r"|实验(?:材料与)?方法|研究方法|EXPERIMENTAL|Methodology|材料与方法|方\s*法)\s*$", "methods"),
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:RESULTS?\s*(?:AND\s+)?(?:DISCUSSION)?"
     r"|实验结果|结\s*果|FINDINGS?)\s*$", "results"),
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:DISCUSSION|讨\s*论)\s*$", "discussion"),
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:CONCLUSIONS?\b|结\s*论|总\s*结)\s*$", "conclusion"),
    (r"(?i)^[\s#]*(?:\d+\.?\s*)?(?:REFERENCES?|参考文献|Bibliography"
     r"|Literature\s+Cited)\s*$", "references"),
    (r"(?i)^[\s#]*(?:ACKNOWLEDGMENTS?|ACKNOWLEDGEMENTS?|致\s*谢)\s*$", "acknowledgments"),
]


def _detect_sections(text: str) -> dict[str, str]:
    """Split text into IMRaD sections."""
    lines = text.split("\n")
    sections: dict[str, list[str]] = {}
    current_section = "preamble"
    current_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            current_lines.append("")
            continue

        matched = False
        for pattern, section_name in _SECTION_PATTERNS:
            if re.match(pattern, stripped) and len(stripped) < 80:
                if current_lines:
                    sections[current_section] = current_lines
                current_section = section_name
                current_lines = []
                matched = True
                break

        if not matched:
            current_lines.append(line)

    if current_lines:
        sections[current_section] = current_lines

    result = {}
    for name, content_lines in sections.items():
        content = "\n".join(content_lines).strip()
        content = re.sub(r"\n{3,}", "\n\n", content)
        if content:
            result[name] = content
    return result


# ─── Metadata extraction ──────────────────────────────────────────────────


def _extract_doi(text: str) -> str:
    patterns = [
        r"(?:DOI|doi)[\s:：]*((?:10\.\d{4,}/[^\s,;\"'<>]+))",
        r"(?:https?://)?(?:dx\.)?doi\.org/(10\.\d{4,}/[^\s,;\"'<>]+)",
        r"(?:10\.\d{4,}/[^\s,;\"'<>]{5,})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text[:8000])
        if match:
            doi = match.group(1) if match.lastindex else match.group(0)
            return doi.rstrip(".,;:)")
    return ""


def _extract_pmid(text: str) -> str:
    patterns = [
        r"(?:PMID|pmid)[\s:：]*(\d{6,9})",
        r"pubmed\.(?:ncbi\.)?nlm\.nih\.gov/?(\d{6,9})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text[:10000])
        if match:
            return match.group(1)
    return ""


def _extract_keywords(text: str) -> list[str]:
    keywords: list[str] = []
    en_patterns = [
        r"(?:Keywords?|Key\s*words?)[\s:：]+([^\n]{10,300})",
        r"(?:Index\s*terms?)[\s:：]+([^\n]{10,300})",
    ]
    for pattern in en_patterns:
        match = re.search(pattern, text[:8000], re.IGNORECASE)
        if match:
            kws = re.split(r"[;,，；]", match.group(1))
            keywords.extend(kw.strip() for kw in kws if kw.strip())

    cn_match = re.search(r"关键词[\s:：]+([^\n]{5,300})", text[:8000])
    if cn_match:
        kws = re.split(r"[;；,，]", cn_match.group(1))
        keywords.extend(kw.strip() for kw in kws if kw.strip())

    seen: set[str] = set()
    unique: list[str] = []
    for kw in keywords:
        kw_clean = kw.strip().strip(".")
        if kw_clean.lower() not in seen and len(kw_clean) > 1:
            seen.add(kw_clean.lower())
            unique.append(kw_clean)
    return unique[:15]


def _extract_references(text: str) -> list[dict[str, str]]:
    refs: list[dict[str, str]] = []
    ref_pattern = re.compile(
        r"(?:^|\n)\s*(?:\[(\d+)\]|(\d+)[.)])\s+(.+?)(?=(?:\n\s*(?:\[\d+\]|\d+[.)])\s)|\Z)",
        re.DOTALL,
    )
    for match in ref_pattern.finditer(text):
        num = match.group(1) or match.group(2)
        content = match.group(3).strip()
        content = re.sub(r"\s+", " ", content)
        if content:
            refs.append({"number": num, "text": content[:500]})
    return refs[:50]


def _extract_authors_from_text(text: str) -> list[str]:
    """Extract author names from paper text.

    Looks for author patterns near the title (first 2000 chars).
    """
    header = text[:2000]

    # Pattern: "Author1, Author2, Author3" or "Author1; Author2; Author3"
    # Usually between title and abstract
    # Look for lines with multiple capitalized words separated by commas
    lines = header.split("\n")
    authors: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped or len(stripped) < 5:
            continue

        # Skip if it looks like title, abstract, DOI, etc.
        if re.match(r"(?i)^(abstract|doi|keywords?|http|www)", stripped):
            break

        # Author line: multiple names separated by comma or semicolon
        # Names typically have 2+ words starting with uppercase
        if re.search(r"[,;，；]", stripped):
            parts = re.split(r"[,;，；]", stripped)
            name_count = 0
            for part in parts:
                part = part.strip()
                # Check if it looks like a name (2+ words, capitalized)
                words = part.split()
                if len(words) >= 2 and all(w[0].isupper() for w in words if w and w[0].isalpha()):
                    name_count += 1
                    authors.append(part)

            if name_count >= 2:
                break  # Found author line
            else:
                authors.clear()  # Not an author line, reset

    # Also check for superscript-style affiliations: "Name1,2, Name3,4"
    if not authors:
        for line in lines[:15]:
            stripped = line.strip()
            # Pattern: names with superscript numbers
            if re.search(r"[A-Z][a-z]+\s+[A-Z][a-z]+.*\d", stripped):
                # Clean superscript numbers
                cleaned = re.sub(r"[,]\s*\d+[\d,]*", ",", stripped)
                cleaned = re.sub(r"\d+[\d,]*", "", cleaned)
                parts = re.split(r"[,;]", cleaned)
                for p in parts:
                    p = p.strip()
                    if len(p) > 3 and re.search(r"[A-Z][a-z]+", p):
                        authors.append(p)
                if authors:
                    break

    return authors[:20]


# ─── LLM intelligent extraction ──────────────────────────────────────────


def _llm_extract_structured(markdown: str) -> dict[str, Any] | None:
    """Use LLM to extract structured data from paper markdown.

    Extracts: title, authors, key findings, methods summary,
    biological entities (genes, proteins, diseases).
    """
    try:
        from biological_code.models.deepseek import get_deepseek_client

        client = get_deepseek_client()
        if not client.is_available:
            return None

        # Truncate for LLM context
        text = markdown[:6000]

        prompt = f"""Analyze this scientific paper and extract structured information.
Reply with ONLY a JSON object (no markdown, no explanation).

Paper text:
{text}

Extract:
{{
  "title": "paper title",
  "authors": ["Author1", "Author2"],
  "journal": "journal name",
  "year": "2024",
  "abstract_summary": "2-3 sentence summary of the abstract",
  "key_findings": ["finding 1", "finding 2", "finding 3"],
  "methods_summary": "brief summary of methods used",
  "biological_entities": {{
    "genes": ["GENE1", "GENE2"],
    "proteins": ["Protein1"],
    "diseases": ["Disease1"],
    "pathways": ["Pathway1"],
    "organisms": ["Homo sapiens"]
  }},
  "main_conclusion": "one sentence conclusion"
}}"""

        response = client.quick_chat(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1500,
        )

        # Parse JSON from response
        content = response.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()

        return json.loads(content)  # type: ignore[no-any-return]

    except Exception:
        return None


# ─── Main API ──────────────────────────────────────────────────────────────


@bio_tool(
    name="parse_paper_pdf",
    description=(
        "Parse a scientific paper PDF with high precision using MinerU. "
        "Extracts title, authors, DOI, PMID, keywords, abstract, methods, "
        "results, conclusion, tables, figures, equations, and biological entities. "
        "Supports complex layouts (two-column, tables, formulas)."
    ),
    agent="literature",
)
def parse_paper_pdf(pdf_path: str, max_pages: int = 50) -> dict[str, Any]:
    """Parse a PDF paper with MinerU + LLM intelligent extraction.

    Args:
        pdf_path: Local path to the PDF file.
        max_pages: Maximum pages to process.

    Returns:
        Dict with extracted sections, metadata, tables, figures, equations,
        biological entities, and key findings.
    """
    _check_pdf_available()

    # Step 1: Extract text (MinerU → pypdf fallback)
    extracted = None
    if MINERU_AVAILABLE:
        try:
            extracted = _extract_with_mineru(pdf_path, end_page=max_pages)
        except Exception:
            extracted = None  # Fall through to pypdf

    if extracted is None:
        if PYPDF_AVAILABLE:
            extracted = _extract_with_pypdf(pdf_path, max_pages)
        else:
            raise ToolError("pdf_parser", "Both MinerU and pypdf failed")

    markdown = extracted["markdown"]
    if not markdown.strip():
        return {
            "error": "Could not extract text from PDF (may be scanned/image-based).",
            "path": pdf_path,
            "suggestion": "Try OCR tools for scanned PDFs.",
        }

    # Step 2: Section detection
    sections = _detect_sections(markdown)

    # Step 3: Basic metadata extraction
    doi = _extract_doi(markdown)
    pmid = _extract_pmid(markdown)
    keywords = _extract_keywords(markdown)
    authors = _extract_authors_from_text(markdown)
    ref_text = sections.get("references", "")
    references = _extract_references(ref_text) if ref_text else []

    # Step 4: LLM intelligent extraction
    llm_data = _llm_extract_structured(markdown)

    # Merge LLM results with regex results
    title = ""
    if llm_data:
        title = llm_data.get("title", "")
        if not authors:
            authors = llm_data.get("authors", [])
    if not title:
        # Fallback: first substantial line
        for line in markdown.split("\n")[:15]:
            line = line.strip()
            if 10 < len(line) < 300 and not re.match(r"(?i)^(abstract|doi|http)", line):
                title = line
                break

    return {
        "path": pdf_path,
        "title": title,
        "authors": authors,
        "doi": doi,
        "pmid": pmid,
        "keywords": keywords,
        "page_count": extracted["page_count"],
        "sections_found": list(sections.keys()),
        # Sections
        "abstract": sections.get("abstract", "")[:2000],
        "introduction": sections.get("introduction", "")[:2000],
        "methods": sections.get("methods", "")[:3000],
        "results": sections.get("results", "")[:3000],
        "discussion": sections.get("discussion", "")[:2000],
        "conclusion": sections.get("conclusion", "")[:2000],
        # Structured data
        "references_count": len(references),
        "references": references[:30],
        "tables": extracted["tables"][:10],
        "figures": extracted["figures"][:10],
        "equations": extracted["equations"][:10],
        # LLM analysis
        "llm_analysis": {
            "abstract_summary": (llm_data or {}).get("abstract_summary", ""),
            "key_findings": (llm_data or {}).get("key_findings", []),
            "methods_summary": (llm_data or {}).get("methods_summary", ""),
            "biological_entities": (llm_data or {}).get("biological_entities", {}),
            "main_conclusion": (llm_data or {}).get("main_conclusion", ""),
        } if llm_data else None,
        "total_chars": len(markdown),
        "extraction_engine": "mineru" if MINERU_AVAILABLE else "pypdf",
    }


@bio_tool(
    name="extract_pdf_text",
    description="Extract raw text from a PDF file using MinerU (best quality).",
    agent="literature",
)
def extract_pdf_text(pdf_path: str, max_pages: int = 50) -> dict[str, Any]:
    """Extract raw text from a PDF."""
    _check_pdf_available()

    extracted = None
    if MINERU_AVAILABLE:
        try:
            extracted = _extract_with_mineru(pdf_path, end_page=max_pages)
        except Exception:
            extracted = None

    if extracted is None:
        extracted = _extract_with_pypdf(pdf_path, max_pages)

    text = extracted["markdown"]

    return {
        "path": pdf_path,
        "page_count": extracted["page_count"],
        "text_length": len(text),
        "text": text[:10000],
        "extraction_engine": "mineru" if MINERU_AVAILABLE else "pypdf",
    }


@bio_tool(
    name="summarize_paper_pdf",
    description="Parse a PDF and generate an AI-powered structured summary.",
    agent="literature",
)
def summarize_paper_pdf(pdf_path: str, max_pages: int = 20) -> dict[str, Any]:
    """Parse a PDF and generate an LLM-powered summary."""
    _check_pdf_available()

    extracted = None
    if MINERU_AVAILABLE:
        try:
            extracted = _extract_with_mineru(pdf_path, end_page=max_pages)
        except Exception:
            extracted = None

    if extracted is None:
        extracted = _extract_with_pypdf(pdf_path, max_pages)

    markdown = extracted["markdown"]
    if not markdown.strip():
        return {"error": "Could not extract text from PDF.", "path": pdf_path}

    sections = _detect_sections(markdown)
    llm_data = _llm_extract_structured(markdown)

    return {
        "source": "local PDF",
        "path": pdf_path,
        "title": (llm_data or {}).get("title", ""),
        "authors": (llm_data or {}).get("authors", []),
        "doi": _extract_doi(markdown),
        "keywords": _extract_keywords(markdown),
        "page_count": extracted["page_count"],
        "abstract": sections.get("abstract", "")[:2000],
        "methods": sections.get("methods", "")[:2000],
        "results": sections.get("results", "")[:2000],
        "conclusion": sections.get("conclusion", "")[:2000],
        "key_findings": (llm_data or {}).get("key_findings", []),
        "biological_entities": (llm_data or {}).get("biological_entities", {}),
        "main_conclusion": (llm_data or {}).get("main_conclusion", ""),
        "extraction_engine": "mineru" if MINERU_AVAILABLE else "pypdf",
    }
