"""CAJ (China Academic Journals / CNKI) file parser.

CAJ is a proprietary format used by CNKI (中国知网). This module provides
multiple strategies for extracting content:

1. Embedded PDF extraction (some CAJ files contain PDF data)
2. Direct binary text extraction
3. Conversion via external caj2pdf tool (if available)
"""

import re
import struct
from pathlib import Path
from typing import Any

from biological_code.exceptions import ToolError
from biological_code.tools.registry import bio_tool

# Try importing PDF libraries for embedded PDF extraction
try:
    import pypdf
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


# ─── CAJ Binary Format Constants ───

_CAJ_MAGIC = b"\x43\x41\x4a"  # "CAJ" header
_PDF_MAGIC = b"%PDF"           # PDF signature
_KDH_MAGIC = b"\x2d\x2d\x20"  # KDH format header

# CAJ files often have embedded PDF starting at various offsets
_EMBEDDED_PDF_SEARCH_LIMIT = 5 * 1024 * 1024  # Search first 5MB


def _find_embedded_pdf(file_path: Path) -> bytes | None:
    """Search for embedded PDF data within a CAJ file.

    Some CAJ files (especially newer ones from CNKI) contain
    a complete PDF embedded after a proprietary header.

    Returns the PDF bytes if found, None otherwise.
    """
    data = file_path.read_bytes()

    # Strategy 1: Look for %PDF signature at known offsets
    # CNKI often places PDF data after a fixed-size header
    known_offsets = [0x2800, 0x4000, 0x8000, 0x10000, 0x20000]
    for offset in known_offsets:
        if offset < len(data) and data[offset:offset + 4] == _PDF_MAGIC:
            return data[offset:]

    # Strategy 2: Scan for %PDF in the first N bytes
    pdf_start = data.find(_PDF_MAGIC, 0, _EMBEDDED_PDF_SEARCH_LIMIT)
    if pdf_start != -1:
        return data[pdf_start:]

    return None


def _extract_text_from_caj_binary(file_path: Path) -> str:
    """Extract readable text directly from CAJ binary structure.

    CAJ files store text in a proprietary binary format.
    This function extracts Unicode/UTF-8 text fragments.
    """
    data = file_path.read_bytes()

    # Strategy: Look for UTF-16LE encoded text blocks (common in CAJ)
    text_parts = []

    # Try UTF-16LE decoding of aligned 2-byte sequences
    # Skip the first 0x1000 bytes (header area)
    i = 0x1000
    while i < len(data) - 1:
        # Look for runs of printable UTF-16LE characters
        chars = []
        while i < len(data) - 1:
            code = struct.unpack_from("<H", data, i)[0]
            if (0x20 <= code <= 0x7E) or (0x4E00 <= code <= 0x9FFF) or (0x3000 <= code <= 0x303F) or code in (0x0A, 0x0D, 0x09):
                chars.append(chr(code))
                i += 2
            else:
                break

        if len(chars) >= 10:  # Only keep substantial text runs
            text_parts.append("".join(chars))

        i += 2  # Move past the non-matching byte

    if text_parts:
        combined = "\n\n".join(text_parts)
        # Filter out binary noise: require at least 30% printable ASCII/CJK characters
        printable_ratio = sum(
            1 for c in combined
            if (0x20 <= ord(c) <= 0x7E) or (0x4E00 <= ord(c) <= 0x9FFF) or c in "\n\r\t"
        ) / max(len(combined), 1)
        if printable_ratio >= 0.3 and len(combined.strip()) >= 20:
            return combined

    # Fallback: try UTF-8
    try:
        text = data.decode("utf-8", errors="ignore")
        # Filter out binary garbage
        printable = re.sub(r"[^\x09\x0A\x0D\x20-\x7E一-鿿　-〿]", "", text)
        # Check for repetitive noise (e.g., "CAJCAJCAJ...")
        if len(printable.strip()) >= 100:
            unique_chars = len(set(printable.replace("\n", "").replace(" ", "")))
            if unique_chars >= 10:
                return printable
        return ""
    except Exception:
        return ""


def _extract_caj_metadata(file_path: Path) -> dict[str, Any]:
    """Extract metadata from CAJ file header."""
    data = file_path.read_bytes()

    metadata = {
        "format": "CAJ",
        "file_size": len(data),
        "is_caj": data[:3] == _CAJ_MAGIC,
        "is_kdh": data[:3] == _KDH_MAGIC,
    }

    # Try to find title in header (CAJ stores it as UTF-16LE)
    # Title is typically at offset 0x200-0x400
    for offset in [0x200, 0x300, 0x400]:
        try:
            title_bytes = data[offset:offset + 200]
            title = title_bytes.decode("utf-16le", errors="ignore").strip()
            # Filter out non-printable chars
            title = re.sub(r"[\x00-\x1f]", "", title)
            if len(title) > 5 and len(title) < 200:
                metadata["title_guess"] = title
                break
        except Exception:
            continue

    return metadata


def _convert_with_caj2pdf(caj_path: str, output_dir: str) -> str | None:
    """Try converting CAJ to PDF using caj2pdf tool.

    Returns path to converted PDF, or None if conversion fails.
    """
    import subprocess
    import shutil

    # Check if caj2pdf is available
    caj2pdf = shutil.which("caj2pdf")
    if not caj2pdf:
        return None

    try:
        output_path = str(Path(output_dir) / (Path(caj_path).stem + ".pdf"))
        result = subprocess.run(
            [caj2pdf, caj_path, "-o", output_path],
            capture_output=True,
            timeout=60,
        )
        if result.returncode == 0 and Path(output_path).exists():
            return output_path
    except Exception:
        pass

    return None


@bio_tool(
    name="parse_caj_file",
    description=(
        "Parse a CAJ file from CNKI (中国知网) and extract structured content. "
        "Supports CAJ and KDH formats. Returns title, abstract, body text, and references."
    ),
)
def parse_caj_file(file_path: str, max_chars: int = 50000) -> dict[str, Any]:
    """Parse a CAJ file and extract its content.

    Uses multiple strategies in order:
    1. Embedded PDF extraction (highest quality)
    2. External caj2pdf conversion (if installed)
    3. Direct binary text extraction (fallback)

    Args:
        file_path: Path to the CAJ file.
        max_chars: Maximum characters to extract.

    Returns:
        Dict with extracted title, abstract, body, references, and metadata.
    """
    path = Path(file_path)
    if not path.exists():
        raise ToolError("caj_parser", f"File not found: {file_path}")

    suffix = path.suffix.lower()
    if suffix not in (".caj", ".kdh", ".nh"):
        raise ToolError(
            "caj_parser",
            f"Expected .caj/.kdh/.nh file, got: {suffix}",
        )

    metadata = _extract_caj_metadata(path)
    raw_text = ""
    extraction_method = "none"

    # Strategy 1: Try embedded PDF extraction
    pdf_data = _find_embedded_pdf(path)
    if pdf_data:
        extraction_method = "embedded_pdf"
        try:
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                tmp.write(pdf_data)
                tmp_path = tmp.name

            if PDF_AVAILABLE:
                from biological_code.tools.pdf_parser import (
                    _extract_text_from_pdf as pdf_extract,
                    _detect_sections as detect_sections,
                )
                raw_text = pdf_extract(tmp_path, max_pages=50)
                Path(tmp_path).unlink(missing_ok=True)
        except Exception:
            extraction_method = "binary_fallback"

    # Strategy 2: Try caj2pdf external tool
    if not raw_text:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp_dir:
            pdf_path = _convert_with_caj2pdf(str(path), tmp_dir)
            if pdf_path:
                extraction_method = "caj2pdf"
                try:
                    from biological_code.tools.pdf_parser import (
                        _extract_text_from_pdf as pdf_extract,
                    )
                    raw_text = pdf_extract(pdf_path, max_pages=50)
                except Exception:
                    extraction_method = "binary_fallback"

    # Strategy 3: Direct binary text extraction
    if not raw_text:
        extraction_method = "binary_extraction"
        raw_text = _extract_text_from_caj_binary(path)

    if not raw_text.strip() or len(raw_text.strip()) < 20:
        return {
            "error": (
                "Could not extract meaningful text from CAJ file (too short or empty). "
                "Try converting to PDF using CNKI's built-in export, "
                "or install caj2pdf: https://github.com/skywind3000/caj2pdf"
            ),
            "path": str(path),
            "metadata": metadata,
            "total_chars": len(raw_text.strip()),
        }

    # Apply the same section detection as PDF parser
    from biological_code.tools.pdf_parser import _detect_sections
    sections = _detect_sections(raw_text)

    # Extract DOI from text if present
    doi = ""
    doi_match = re.search(
        r"(?:DOI|doi)[\s:：]*((?:10\.\d{4,}/[^\s,;]+))",
        raw_text[:5000],
    )
    if doi_match:
        doi = doi_match.group(1)

    # Extract keywords
    keywords = _extract_keywords(raw_text)

    # Limit total output
    if len(raw_text) > max_chars:
        raw_text = raw_text[:max_chars]

    return {
        "path": str(path),
        "format": metadata.get("format", "CAJ"),
        "extraction_method": extraction_method,
        "title": metadata.get("title_guess", "") or sections.get("preamble", "")[:100],
        "doi": doi,
        "keywords": keywords,
        "sections_found": list(sections.keys()),
        "abstract": sections.get("abstract", ""),
        "introduction": sections.get("introduction", "")[:2000],
        "methods": sections.get("methods", "")[:3000],
        "results": sections.get("results", "")[:3000],
        "conclusion": sections.get("conclusion", "")[:2000],
        "references_preview": sections.get("references", "")[:1500],
        "total_chars": len(raw_text),
    }


@bio_tool(
    name="caj_to_pdf",
    description="Convert a CAJ file to PDF format for better compatibility.",
)
def caj_to_pdf(caj_path: str, output_path: str = "") -> dict[str, Any]:
    """Convert CAJ to PDF.

    Args:
        caj_path: Path to the CAJ file.
        output_path: Optional output PDF path (default: same name, .pdf extension).

    Returns:
        Dict with conversion result and output path.
    """
    path = Path(caj_path)
    if not path.exists():
        raise ToolError("caj_parser", f"File not found: {caj_path}")

    if not output_path:
        output_path = str(path.with_suffix(".pdf"))

    # Try embedded PDF extraction first
    pdf_data = _find_embedded_pdf(path)
    if pdf_data:
        Path(output_path).write_bytes(pdf_data)
        return {
            "success": True,
            "method": "embedded_extraction",
            "output_path": output_path,
            "file_size": len(pdf_data),
        }

    # Try caj2pdf
    pdf_path = _convert_with_caj2pdf(caj_path, str(Path(output_path).parent))
    if pdf_path:
        return {
            "success": True,
            "method": "caj2pdf",
            "output_path": pdf_path,
        }

    return {
        "success": False,
        "error": (
            "Could not convert CAJ to PDF. "
            "Install caj2pdf: https://github.com/skywind3000/caj2pdf"
        ),
    }


def _extract_keywords(text: str) -> list[str]:
    """Extract keywords from paper text.

    Looks for common keyword patterns in Chinese and English papers.
    """
    keywords = []

    # English pattern: "Keywords: word1, word2, word3"
    en_match = re.search(
        r"(?:Keywords?|Key\s*words?)[\s:：]+([^\n]{10,200})",
        text[:5000],
        re.IGNORECASE,
    )
    if en_match:
        kws = re.split(r"[;,，；]", en_match.group(1))
        keywords.extend(kw.strip() for kw in kws if kw.strip())

    # Chinese pattern: "关键词：词1；词2；词3"
    cn_match = re.search(
        r"关键词[\s:：]+([^\n]{5,200})",
        text[:5000],
    )
    if cn_match:
        kws = re.split(r"[;；,，]", cn_match.group(1))
        keywords.extend(kw.strip() for kw in kws if kw.strip())

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for kw in keywords:
        kw_lower = kw.lower()
        if kw_lower not in seen and len(kw) > 1:
            seen.add(kw_lower)
            unique.append(kw)

    return unique[:15]
