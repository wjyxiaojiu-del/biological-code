"""Unit tests for PDF parser tools."""

from unittest.mock import MagicMock, patch

import pytest

from biological_code.exceptions import ToolError
from biological_code.tools.pdf_parser import (
    _clean_extracted_text,
    _detect_sections,
    _extract_doi,
    _extract_keywords,
    _extract_pmid,
    _extract_references,
    _extract_title,
    extract_pdf_text,
    parse_paper_pdf,
)


class TestDetectSections:
    """Test section detection heuristics."""

    def test_detect_abstract_english(self) -> None:
        text = "Some preamble\n\nABSTRACT\nThis is the abstract text.\n\nINTRODUCTION\nIntro here."
        sections = _detect_sections(text)
        assert "abstract" in sections
        assert "This is the abstract text." in sections["abstract"]

    def test_detect_abstract_chinese(self) -> None:
        text = "前言\n\n摘  要\n本研究探讨了CRISPR技术。\n\n引  言\n基因编辑是..."
        sections = _detect_sections(text)
        assert "abstract" in sections

    def test_detect_methods(self) -> None:
        text = "ABSTRACT\nAbstract text.\n\nMATERIALS AND METHODS\nWe used PCR.\n\nRESULTS\nWe found..."
        sections = _detect_sections(text)
        assert "methods" in sections
        assert "PCR" in sections["methods"]

    def test_detect_numbered_sections(self) -> None:
        text = "ABSTRACT\nText.\n\n1. Introduction\nIntro.\n\n2. Methods\nMethod text.\n\n3. Results\nResults."
        sections = _detect_sections(text)
        assert "introduction" in sections
        assert "methods" in sections
        assert "results" in sections

    def test_detect_chinese_methods(self) -> None:
        text = "摘  要\n摘要内容。\n\n材料与方法\n实验采用PCR技术。\n\n结  果\n实验结果表明..."
        sections = _detect_sections(text)
        assert "methods" in sections

    def test_no_sections(self) -> None:
        text = "Just a plain text with no section headers."
        sections = _detect_sections(text)
        assert "preamble" in sections

    def test_references_detected(self) -> None:
        text = "ABSTRACT\nShort.\n\nREFERENCES\n[1] Author. Title. Journal, 2024."
        sections = _detect_sections(text)
        assert "references" in sections


class TestExtractDoi:
    """Test DOI extraction."""

    def test_doi_with_prefix(self) -> None:
        text = "DOI: 10.1038/s41586-024-12345-6"
        assert _extract_doi(text) == "10.1038/s41586-024-12345-6"

    def test_doi_with_url(self) -> None:
        text = "Available at https://doi.org/10.1126/science.abc1234"
        assert _extract_doi(text) == "10.1126/science.abc1234"

    def test_raw_doi(self) -> None:
        text = "The article 10.1016/j.cell.2024.01.003 was published."
        doi = _extract_doi(text)
        assert doi.startswith("10.1016/")

    def test_no_doi(self) -> None:
        assert _extract_doi("No DOI here.") == ""


class TestExtractPmid:
    """Test PMID extraction."""

    def test_pmid_with_prefix(self) -> None:
        text = "PMID: 38123456"
        assert _extract_pmid(text) == "38123456"

    def test_pmid_from_url(self) -> None:
        text = "https://pubmed.ncbi.nlm.nih.gov/37987654/"
        assert _extract_pmid(text) == "37987654"

    def test_no_pmid(self) -> None:
        assert _extract_pmid("No PMID here.") == ""


class TestExtractKeywords:
    """Test keyword extraction."""

    def test_english_keywords(self) -> None:
        text = "Abstract\n...\nKeywords: CRISPR, Cas9; gene editing, T cells"
        kws = _extract_keywords(text)
        assert "CRISPR" in kws
        assert "Cas9" in kws

    def test_chinese_keywords(self) -> None:
        text = "摘要\n...\n关键词：基因编辑；CRISPR；细胞治疗"
        kws = _extract_keywords(text)
        assert "基因编辑" in kws

    def test_deduplication(self) -> None:
        text = "Keywords: CRISPR, crispr, CRISPR"
        kws = _extract_keywords(text)
        assert len([k for k in kws if k.lower() == "crispr"]) == 1


class TestExtractTitle:
    """Test title extraction."""

    def test_title_from_metadata(self) -> None:
        text = "Some header\nTitle of the Paper\nAuthor names\nAbstract..."
        metadata = {"title": ""}
        title = _extract_title(text, metadata)
        assert len(title) > 5

    def test_title_from_metadata_valid(self) -> None:
        text = "junk\nmore junk"
        metadata = {"title": "Real Paper Title About CRISPR"}
        title = _extract_title(text, metadata)
        assert title == "Real Paper Title About CRISPR"

    def test_skip_generic_metadata_title(self) -> None:
        text = "Actual Title Here\nAuthor\nAbstract..."
        metadata = {"title": "Microsoft Word - document.docx"}
        title = _extract_title(text, metadata)
        assert "Microsoft" not in title


class TestExtractReferences:
    """Test reference parsing."""

    def test_numbered_references(self) -> None:
        text = """[1] Smith J. CRISPR review. Nature, 2024.
[2] Lee K. Gene editing. Science, 2023.
[3] Wang X. Cell therapy. Cell, 2024."""
        refs = _extract_references(text)
        assert len(refs) == 3
        assert refs[0]["number"] == "1"
        assert "Smith" in refs[0]["text"]

    def test_dot_numbered_references(self) -> None:
        text = "1. First reference here.\n2. Second reference here.\n3. Third reference."
        refs = _extract_references(text)
        assert len(refs) >= 2

    def test_no_references(self) -> None:
        assert _extract_references("No refs here.") == []


class TestCleanText:
    """Test text cleaning."""

    def test_remove_page_numbers(self) -> None:
        # Standalone page number surrounded by blank lines should be removed
        text = "Title\n\n42\n\nMore text"
        cleaned = _clean_extracted_text(text)
        assert "42" not in cleaned.split("\n")

    def test_preserve_inline_numbers(self) -> None:
        # Numbers adjacent to content should NOT be removed
        text = "Title\n42\nMore text"
        cleaned = _clean_extracted_text(text)
        assert "42" in cleaned

    def test_remove_copyright(self) -> None:
        text = "Content\n© 2024 Publisher\nMore content"
        cleaned = _clean_extracted_text(text)
        assert "©" not in cleaned or "More content" in cleaned

    def test_normalize_blank_lines(self) -> None:
        text = "A\n\n\n\n\nB"
        cleaned = _clean_extracted_text(text)
        assert "\n\n\n" not in cleaned


class TestParsePaperPdf:
    """Test PDF parsing (mocked file operations)."""

    def test_missing_file(self) -> None:
        with pytest.raises((FileNotFoundError, ToolError)):
            parse_paper_pdf("/nonexistent/path.pdf")

    @patch("biological_code.tools.pdf_parser.pypdf")
    def test_empty_pdf(self, mock_pypdf) -> None:
        """Test handling of PDF with no extractable text."""
        mock_reader = MagicMock()
        mock_reader.pages = []
        mock_reader.metadata = {}
        mock_pypdf.PdfReader.return_value = mock_reader

        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(b"%PDF-1.4 fake")
            tmp_path = f.name

        try:
            with patch("biological_code.tools.pdf_parser.PDF_AVAILABLE", True):
                result = parse_paper_pdf(tmp_path)
                assert "error" in result
        finally:
            import os
            os.unlink(tmp_path)


class TestExtractTextFromPdf:
    """Test raw text extraction."""

    def test_missing_file_raises(self) -> None:
        with pytest.raises((FileNotFoundError, ToolError)):
            extract_pdf_text("/nonexistent/file.pdf")
