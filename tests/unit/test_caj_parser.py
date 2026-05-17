"""Unit tests for CAJ parser."""

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from biological_code.tools.caj_parser import (
    _find_embedded_pdf,
    _extract_text_from_caj_binary,
    _extract_caj_metadata,
    _extract_keywords,
    parse_caj_file,
)


class TestFindEmbeddedPdf:
    """Test embedded PDF detection in CAJ files."""

    def test_no_embedded_pdf(self, tmp_path) -> None:
        """Test CAJ file without embedded PDF."""
        caj_file = tmp_path / "test.caj"
        caj_file.write_bytes(b"CAJ\x00" * 1000)

        result = _find_embedded_pdf(caj_file)
        assert result is None

    def test_embedded_pdf_at_known_offset(self, tmp_path) -> None:
        """Test CAJ file with PDF at known offset."""
        caj_file = tmp_path / "test.caj"
        # Create a fake CAJ with PDF at offset 0x2800
        data = b"\x00" * 0x2800 + b"%PDF-1.4 fake pdf content here"
        caj_file.write_bytes(data)

        result = _find_embedded_pdf(caj_file)
        assert result is not None
        assert result.startswith(b"%PDF")

    def test_embedded_pdf_at_scan_offset(self, tmp_path) -> None:
        """Test CAJ file with PDF at non-standard offset."""
        caj_file = tmp_path / "test.caj"
        # PDF at a non-standard offset
        data = b"\x00" * 500 + b"%PDF-1.7 another fake pdf"
        caj_file.write_bytes(data)

        result = _find_embedded_pdf(caj_file)
        assert result is not None


class TestExtractTextFromCajBinary:
    """Test direct binary text extraction."""

    def test_extract_utf16le_text(self, tmp_path) -> None:
        """Test extraction of UTF-16LE encoded text."""
        caj_file = tmp_path / "test.caj"
        # Header + UTF-16LE text
        header = b"\x00" * 0x1000
        text = "This is a test sentence for extraction.".encode("utf-16le")
        caj_file.write_bytes(header + text)

        result = _extract_text_from_caj_binary(caj_file)
        assert "test sentence" in result

    def test_empty_file(self, tmp_path) -> None:
        """Test with empty file."""
        caj_file = tmp_path / "empty.caj"
        caj_file.write_bytes(b"")

        result = _extract_text_from_caj_binary(caj_file)
        assert result == "" or len(result) == 0


class TestExtractKeywords:
    """Test keyword extraction from text."""

    def test_english_keywords(self) -> None:
        text = "Abstract\nSome text.\nKeywords: CRISPR, Cas9, gene editing; T cells"
        keywords = _extract_keywords(text)
        assert "CRISPR" in keywords
        assert "Cas9" in keywords

    def test_chinese_keywords(self) -> None:
        text = "摘要\n一些文本。\n关键词：基因编辑；CRISPR；细胞治疗"
        keywords = _extract_keywords(text)
        assert "基因编辑" in keywords

    def test_no_keywords(self) -> None:
        text = "Just some random text without any keyword markers."
        keywords = _extract_keywords(text)
        assert keywords == []


class TestParseCajFile:
    """Test the main parse_caj_file function."""

    def test_missing_file(self) -> None:
        with pytest.raises(Exception):
            parse_caj_file("/nonexistent/file.caj")

    def test_wrong_extension(self, tmp_path) -> None:
        """Test with wrong file extension."""
        bad_file = tmp_path / "test.txt"
        bad_file.write_bytes(b"not a caj file")

        with pytest.raises(Exception):
            parse_caj_file(str(bad_file))

    def test_empty_caj_file(self, tmp_path) -> None:
        """Test with empty CAJ file."""
        caj_file = tmp_path / "empty.caj"
        caj_file.write_bytes(b"CAJ\x00" * 100)

        result = parse_caj_file(str(caj_file))
        # Should return error or empty extraction
        assert "error" in result or result.get("total_chars", 0) == 0
