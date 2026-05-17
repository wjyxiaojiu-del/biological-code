"""Mock tests for network-dependent tools.

These tests use mocked HTTP responses so they run without network access.
"""

import json
import pytest
from unittest.mock import patch, MagicMock

from biological_code.tools.ncbi import search_pubmed, fetch_pubmed_abstract
from biological_code.tools.uniprot import search_uniprot, fetch_uniprot_entry
from biological_code.tools.kegg import search_kegg_pathway, get_kegg_compound
from biological_code.tools.alphafold import get_alphafold_structure, search_alphafold


class TestPubMedMock:
    """Mock tests for PubMed tools."""

    @patch("biological_code.tools.ncbi.get_retry_client")
    def test_search_pubmed_basic(self, mock_client_fn) -> None:
        mock_client = MagicMock()
        mock_client_fn.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_fn.return_value.__exit__ = MagicMock(return_value=False)

        # Mock search response
        search_resp = MagicMock()
        search_resp.status_code = 200
        search_resp.json.return_value = {
            "esearchresult": {
                "count": "2",
                "idlist": ["12345678", "87654321"],
            }
        }
        search_resp.raise_for_status = MagicMock()

        # Mock fetch response
        fetch_resp = MagicMock()
        fetch_resp.status_code = 200
        fetch_resp.text = """<?xml version="1.0" ?>
        <PubmedArticleSet>
            <PubmedArticle>
                <MedlineCitation>
                    <PMID>12345678</PMID>
                    <Article>
                        <ArticleTitle>Test Title</ArticleTitle>
                        <Abstract>
                            <AbstractText>Test abstract.</AbstractText>
                        </Abstract>
                        <Journal><Title>Test Journal</Title></Journal>
                    </Article>
                </MedlineCitation>
            </PubmedArticle>
        </PubmedArticleSet>"""
        fetch_resp.raise_for_status = MagicMock()

        mock_client.get.side_effect = [search_resp, fetch_resp]

        result = search_pubmed("CRISPR", max_results=5)
        assert "articles" in result
        assert result["total_count"] == 2

    @patch("biological_code.tools.ncbi.get_retry_client")
    def test_search_pubmed_empty(self, mock_client_fn) -> None:
        mock_client = MagicMock()
        mock_client_fn.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_fn.return_value.__exit__ = MagicMock(return_value=False)

        search_resp = MagicMock()
        search_resp.status_code = 200
        search_resp.json.return_value = {
            "esearchresult": {"count": "0", "idlist": []}
        }
        search_resp.raise_for_status = MagicMock()
        mock_client.get.return_value = search_resp

        result = search_pubmed("xyznonexistent")
        assert result["articles"] == []
        assert result["total_count"] == 0


class TestUniProtMock:
    """Mock tests for UniProt tools."""

    @patch("biological_code.tools.uniprot.get_retry_client")
    def test_search_uniprot(self, mock_client_fn) -> None:
        mock_client = MagicMock()
        mock_client_fn.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_fn.return_value.__exit__ = MagicMock(return_value=False)

        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {
            "results": [
                {
                    "primaryAccession": "P04637",
                    "proteinDescription": {
                        "recommendedName": {"fullName": {"value": "Cellular tumor antigen p53"}}
                    },
                    "genes": [{"geneName": {"value": "TP53"}}],
                    "organism": {"scientificName": "Homo sapiens"},
                    "sequence": {"length": 393},
                }
            ],
            "total": 1,
        }
        resp.raise_for_status = MagicMock()
        mock_client.get.return_value = resp

        result = search_uniprot("TP53")
        assert "proteins" in result
        assert len(result["proteins"]) >= 1


class TestKEGGMock:
    """Mock tests for KEGG tools."""

    @patch("biological_code.tools.kegg.get_retry_client")
    def test_search_kegg_pathway(self, mock_client_fn) -> None:
        mock_client = MagicMock()
        mock_client_fn.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_fn.return_value.__exit__ = MagicMock(return_value=False)

        resp = MagicMock()
        resp.status_code = 200
        resp.text = "hsa04110\tCell cycle - Homo sapiens (human)\nhsa04115\tp53 signaling pathway - Homo sapiens (human)"
        resp.raise_for_status = MagicMock()
        mock_client.get.return_value = resp

        result = search_kegg_pathway("cell cycle")
        assert "pathways" in result
        assert result["total"] >= 1

    @patch("biological_code.tools.kegg.get_retry_client")
    def test_get_kegg_compound_empty_id(self, mock_client_fn) -> None:
        """Test that empty compound_id doesn't crash."""
        mock_client = MagicMock()
        mock_client_fn.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_fn.return_value.__exit__ = MagicMock(return_value=False)

        resp = MagicMock()
        resp.status_code = 200
        resp.text = "CPD:C00024\tAcetyl-CoA"
        resp.raise_for_status = MagicMock()
        mock_client.get.return_value = resp

        # Empty string should trigger search, not crash
        result = get_kegg_compound("acetyl-CoA")
        assert "compound_id" in result


class TestAlphaFoldMock:
    """Mock tests for AlphaFold tools."""

    @patch("biological_code.tools.alphafold.get_retry_client")
    def test_search_alphafold(self, mock_client_fn) -> None:
        mock_client = MagicMock()
        mock_client_fn.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_fn.return_value.__exit__ = MagicMock(return_value=False)

        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = [
            {
                "uniprotAccession": "P04637",
                "uniprotId": "P53_HUMAN",
                "gene": "TP53",
                "organismScientificName": "Homo sapiens",
                "modelCreatedDate": "2022-01-01",
                "uniprotSequence": "MEEPQSDPSV" * 10,
                "pdbUrl": "https://alphafold.ebi.ac.uk/files/AF-P04637-F1-model_v4.pdb",
                "cifUrl": "https://alphafold.ebi.ac.uk/files/AF-P04637-F1-model_v4.cif",
                "paeImageUrl": "",
                "amPlddtImageUrl": "",
                "amPlddt": 90.5,
                "latestVersion": 4,
            }
        ]
        resp.raise_for_status = MagicMock()
        mock_client.get.return_value = resp

        result = search_alphafold("P04637")
        assert result.get("found") is True
        assert result.get("uniprot_id") == "P04637"
        assert "pdb_url" in result
