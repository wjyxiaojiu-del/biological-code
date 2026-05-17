"""Unit tests for local BioPython tools."""

import pytest

from biological_code.tools.local.biopython_tools import (
    parse_fasta,
    translate_dna,
    reverse_complement,
    find_orfs,
    gc_content,
    design_primers,
)


class TestParseFasta:
    """Tests for FASTA parsing."""

    def test_basic_fasta(self) -> None:
        result = parse_fasta(">gene1\nATCGATCGATCG")
        assert result["header"] == "gene1"
        assert result["length"] == 12
        assert result["gc_content"] == 50.0

    def test_multiline_sequence(self) -> None:
        result = parse_fasta(">seq\nATCG\nGCTA\n")
        assert result["length"] == 8
        assert result["a_count"] == 2

    def test_no_header(self) -> None:
        result = parse_fasta("ATCGATCG")
        assert result["header"] == "unnamed"
        assert result["length"] == 8

    def test_empty_sequence(self) -> None:
        result = parse_fasta("")
        assert result["length"] == 0
        assert result["gc_content"] == 0

    def test_all_gc(self) -> None:
        result = parse_fasta("GCGCGCGC")
        assert result["gc_content"] == 100.0

    def test_all_at(self) -> None:
        result = parse_fasta("ATATATAT")
        assert result["gc_content"] == 0.0


class TestTranslateDna:
    """Tests for DNA translation."""

    def test_basic_translation(self) -> None:
        result = translate_dna("ATGAAATTT")
        assert result["protein_sequence"] == "MKF"
        assert result["dna_length"] == 9
        assert result["protein_length"] == 3

    def test_with_stop_codon(self) -> None:
        result = translate_dna("ATGAAATAA")
        assert result["protein_sequence"] == "MK"
        assert result["stop_codons"] >= 1

    def test_translation_table(self) -> None:
        result = translate_dna("ATGAAATTT", table=1)
        assert result["translation_table"] == 1

    def test_to_stop_false(self) -> None:
        result = translate_dna("ATGAAATAA", to_stop=False)
        assert "*" in result["protein_sequence"]


class TestReverseComplement:
    """Tests for reverse complement."""

    def test_basic(self) -> None:
        result = reverse_complement("ATCG")
        assert result["reverse_complement"] == "CGAT"

    def test_palindrome(self) -> None:
        result = reverse_complement("AATT")
        assert result["reverse_complement"] == "AATT"

    def test_preserves_length(self) -> None:
        result = reverse_complement("ATCGATCG")
        assert result["original_length"] == 8
        assert len(result["reverse_complement"]) == 8


class TestFindOrfs:
    """Tests for ORF finding."""

    def test_basic_orf(self) -> None:
        # ATG (M) ... TAA (stop)
        result = find_orfs("ATGAAATAA", min_length=3)
        assert result["orf_count"] >= 1
        if result["orfs"]:
            assert result["orfs"][0]["protein"].startswith("M")

    def test_no_orf(self) -> None:
        result = find_orfs("TTTTTTTTT", min_length=30)
        assert result["orf_count"] == 0

    def test_min_length_filter(self) -> None:
        # Short ORF should be filtered out
        result = find_orfs("ATGAAATAA", min_length=300)
        assert result["orf_count"] == 0


class TestGcContent:
    """Tests for GC content calculation."""

    def test_basic(self) -> None:
        result = gc_content("ATCG")
        assert result["gc_content"] == 50.0
        assert result["length"] == 4

    def test_with_whitespace(self) -> None:
        result = gc_content("AT CG\nGC")
        assert result["length"] == 6

    def test_empty(self) -> None:
        result = gc_content("")
        assert result["gc_content"] == 0.0
        assert result["length"] == 0

    def test_counts(self) -> None:
        result = gc_content("AATTTTCCGGG")
        assert result["a"] == 2
        assert result["t"] == 4
        assert result["c"] == 2
        assert result["g"] == 3


class TestDesignPrimers:
    """Tests for primer design."""

    def test_basic_primer_design(self) -> None:
        # A reasonably long sequence for primer design
        seq = "ATGCGATCGATCGATCGATCGATCGATCGATCGATCG" * 10
        result = design_primers(seq, product_size_range="100-200", num_primers=3)
        assert "primers" in result
        # Primer3 should find primers for a long enough sequence
        if result.get("primers"):
            p = result["primers"][0]
            assert "forward_seq" in p
            assert "reverse_seq" in p
            assert "forward_tm" in p
            assert "product_size" in p

    def test_invalid_range(self) -> None:
        seq = "ATCG" * 100
        result = design_primers(seq, product_size_range="bad")
        # Should still work with default range
        assert "primers" in result
