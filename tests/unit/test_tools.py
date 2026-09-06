"""Unit tests for biological tools."""

import pytest

from biological_code.exceptions import ToolError, ValidationError
from biological_code.tools.ncbi import _parse_pubmed_xml, search_pubmed
from biological_code.tools.registry import (
    ToolRegistry,
    bio_tool,
    get_registry,
)


class TestToolRegistry:
    """Test suite for tool registration framework."""

    def test_register_and_get(self) -> None:
        """Test basic registration and retrieval."""
        registry = ToolRegistry()

        @bio_tool(name="test_tool_register", description="A test tool")
        def test_tool_register(x: int, y: str = "default") -> dict:
            return {"x": x, "y": y}

        global_tool = get_registry().get("test_tool_register")
        assert global_tool.name == "test_tool_register"
        assert "test" in global_tool.description.lower()
        assert registry.list_tools() == []

    def test_execute_with_validation(self) -> None:
        """Test parameter validation and execution via global registry."""
        @bio_tool(name="add_numbers", description="Add two numbers")
        def add_numbers(a: int, b: int) -> int:
            return a + b

        result = get_registry().execute("add_numbers", {"a": 2, "b": 3})
        assert result == 5

    def test_execute_invalid_params(self) -> None:
        """Test that invalid parameters raise an error."""
        @bio_tool(name="divide_numbers", description="Divide two numbers")
        def divide_numbers(a: float, b: float) -> float:
            return a / b

        with pytest.raises((ValidationError, Exception)):
            get_registry().execute("divide_numbers", {"a": 10})

    def test_tool_not_found(self) -> None:
        """Test accessing a nonexistent tool."""
        registry = ToolRegistry()
        with pytest.raises(ToolError):
            registry.get("nonexistent_tool_xyz")

    def test_schemas_generation(self) -> None:
        """Test that schemas are generated correctly."""
        @bio_tool(name="sample_query", description="Sample query tool")
        def sample_query(query: str, max_results: int = 10) -> dict:
            return {"query": query}

        schemas = get_registry().schemas
        tool_names = [s["function"]["name"] for s in schemas]
        assert "sample_query" in tool_names
        sample_schema = next(s for s in schemas if s["function"]["name"] == "sample_query")
        assert "query" in sample_schema["function"]["parameters"]["properties"]

    def test_tool_registry_independence(self) -> None:
        """Test that new ToolRegistry instances are isolated."""
        reg1 = ToolRegistry()
        reg2 = ToolRegistry()
        assert reg1.list_tools() == []
        assert reg2.list_tools() == []

    def test_schema_has_required_fields(self) -> None:
        """Test that generated schemas have correct structure."""
        @bio_tool(name="schema_check", description="Check schema")
        def schema_check(name: str, count: int = 5) -> dict:
            return {}

        schema = get_registry().get("schema_check").schema
        assert schema["type"] == "function"
        assert schema["function"]["name"] == "schema_check"
        assert "properties" in schema["function"]["parameters"]
        assert "name" in schema["function"]["parameters"]["properties"]

    def test_optional_params_in_schema(self) -> None:
        """Test that optional (defaulted) params are handled correctly."""
        @bio_tool(name="opt_params", description="Optional params test")
        def opt_params(required: str, optional: int = 42, flag: bool = True) -> dict:
            return {}

        schema = get_registry().get("opt_params").schema
        props = schema["function"]["parameters"]["properties"]
        assert "required" in props
        assert "optional" in props
        assert "flag" in props


class TestNCBITools:
    """Integration-style tests for NCBI tools (requires network)."""

    @pytest.mark.slow
    def test_search_pubmed_basic(self) -> None:
        """Test PubMed search with a reliable query."""
        result = search_pubmed("CRISPR Cas9", max_results=3)
        assert "articles" in result
        assert len(result["articles"]) <= 3
        assert result["total_count"] > 0
        if result["articles"]:
            article = result["articles"][0]
            assert "pmid" in article
            assert "title" in article

    @pytest.mark.slow
    def test_search_pubmed_no_results(self) -> None:
        """Test PubMed search with nonsense query."""
        result = search_pubmed("xyzabc123nonexistent", max_results=5)
        assert result["articles"] == []
        assert result["total_count"] == 0


class TestParsePubmedXml:
    """Test XML parsing for PubMed responses."""

    def test_parse_valid_xml(self) -> None:
        """Test parsing a valid PubMed XML response."""
        xml = """<?xml version="1.0" ?>
        <PubmedArticleSet>
            <PubmedArticle>
                <MedlineCitation>
                    <PMID>12345678</PMID>
                    <Article>
                        <ArticleTitle>Test Title</ArticleTitle>
                        <Abstract>
                            <AbstractText>Test abstract content.</AbstractText>
                        </Abstract>
                        <AuthorList>
                            <Author>
                                <LastName>Smith</LastName>
                                <ForeName>John</ForeName>
                            </Author>
                        </AuthorList>
                        <Journal>
                            <Title>Test Journal</Title>
                        </Journal>
                    </Article>
                    <KeywordList>
                        <Keyword>CRISPR</Keyword>
                        <Keyword>Cas9</Keyword>
                    </KeywordList>
                </MedlineCitation>
            </PubmedArticle>
        </PubmedArticleSet>"""

        result = _parse_pubmed_xml(xml, "12345678")
        assert result["pmid"] == "12345678"
        assert result["title"] == "Test Title"
        assert result["abstract"] == "Test abstract content."
        assert "John Smith" in result["authors"]
        assert result["journal"] == "Test Journal"
        assert "CRISPR" in result["keywords"]

    def test_parse_no_article(self) -> None:
        """Test parsing XML with no article."""
        xml = '<?xml version="1.0" ?><PubmedArticleSet></PubmedArticleSet>'
        result = _parse_pubmed_xml(xml, "99999999")
        assert result["pmid"] == "99999999"
        assert "error" in result

    def test_parse_invalid_xml(self) -> None:
        """Test parsing invalid XML."""
        result = _parse_pubmed_xml("not xml at all", "11111111")
        assert result["pmid"] == "11111111"
        assert "error" in result

    def test_parse_abstract_with_label(self) -> None:
        """Test parsing abstract with labeled sections."""
        xml = """<?xml version="1.0" ?>
        <PubmedArticleSet>
            <PubmedArticle>
                <MedlineCitation>
                    <PMID>22222222</PMID>
                    <Article>
                        <ArticleTitle>Labeled Abstract</ArticleTitle>
                        <Abstract>
                            <AbstractText Label="BACKGROUND">Background text.</AbstractText>
                            <AbstractText Label="RESULTS">Results text.</AbstractText>
                        </Abstract>
                    </Article>
                </MedlineCitation>
            </PubmedArticle>
        </PubmedArticleSet>"""

        result = _parse_pubmed_xml(xml, "22222222")
        assert "BACKGROUND" in result["abstract"]
        assert "RESULTS" in result["abstract"]


class TestGlobalRegistry:
    """Tests verifying that real biological tools are auto-registered."""

    def test_real_tools_loaded(self) -> None:
        """Verify that importing tools package registered real tools."""
        tool_names = get_registry().list_tools()
        assert "search_pubmed" in tool_names
        assert "fetch_pubmed_abstract" in tool_names
        assert "search_uniprot" in tool_names
        assert "fetch_uniprot_entry" in tool_names
        assert "get_alphafold_structure" in tool_names
        assert "parse_fasta" in tool_names
        assert "translate_dna" in tool_names
        assert "reverse_complement" in tool_names
        assert "find_orfs" in tool_names
        assert "design_primers" in tool_names
        assert "gc_content" in tool_names
        assert "search_kegg_pathway" in tool_names
        assert "get_kegg_pathway_info" in tool_names
        assert "search_kegg_gene" in tool_names
        assert "get_kegg_compound" in tool_names
