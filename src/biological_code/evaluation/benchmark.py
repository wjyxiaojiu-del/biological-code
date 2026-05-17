"""Benchmark test cases for Agent evaluation.

Each case defines a user query, expected intent, expected tools,
and success criteria. Used to evaluate intent classification accuracy,
tool call accuracy, and task completion.
"""

from dataclasses import dataclass, field


@dataclass
class BenchmarkCase:
    """A single evaluation test case."""

    case_id: str
    category: str  # literature, experiment, bioinfo, mixed
    query: str
    expected_intent: str
    expected_tools: list[str]
    must_mention: list[str] = field(default_factory=list)
    description: str = ""


BENCHMARK_CASES: list[BenchmarkCase] = [
    # ── Literature Cases (5) ──
    BenchmarkCase(
        case_id="L1",
        category="literature",
        query="帮我找几篇关于 ferroptosis 铁死亡的最新文献",
        expected_intent="literature_review",
        expected_tools=["search_pubmed"],
        must_mention=["ferroptosis"],
        description="Basic PubMed literature search",
    ),
    BenchmarkCase(
        case_id="L2",
        category="literature",
        query="Summarize recent papers on CRISPR gene therapy in liver cancer",
        expected_intent="literature_review",
        expected_tools=["search_pubmed"],
        must_mention=["CRISPR", "liver"],
        description="English literature search with topic summary",
    ),
    BenchmarkCase(
        case_id="L3",
        category="literature",
        query="帮我解析这篇PDF论文，提取摘要和方法部分",
        expected_intent="literature_review",
        expected_tools=["parse_paper_pdf"],
        must_mention=[],
        description="PDF paper parsing",
    ),
    BenchmarkCase(
        case_id="L4",
        category="literature",
        query="查找 PMID 38123456 的摘要内容",
        expected_intent="literature_review",
        expected_tools=["fetch_pubmed_abstract"],
        must_mention=[],
        description="Fetch specific PubMed abstract by PMID",
    ),
    BenchmarkCase(
        case_id="L5",
        category="literature",
        query="找5篇关于植物干旱胁迫响应的综述文章，并总结主要研究方向",
        expected_intent="literature_review",
        expected_tools=["search_pubmed"],
        must_mention=["干旱", "drought"],
        description="Chinese literature search with synthesis",
    ),
    # ── Experiment Cases (5) ──
    BenchmarkCase(
        case_id="E1",
        category="experiment",
        query="帮我设计一个PCR扩增实验，给出引物设计",
        expected_intent="experiment_design",
        expected_tools=["design_primers"],
        must_mention=["PCR", "primer"],
        description="PCR primer design",
    ),
    BenchmarkCase(
        case_id="E2",
        category="experiment",
        query="Design a CRISPR knockout experiment for TP53 in HCT116 cells",
        expected_intent="experiment_design",
        expected_tools=[],
        must_mention=["CRISPR", "TP53"],
        description="CRISPR experiment design",
    ),
    BenchmarkCase(
        case_id="E3",
        category="experiment",
        query="帮我计算配制 500mL 的 1x PBS 缓冲液需要多少试剂",
        expected_intent="experiment_design",
        expected_tools=[],
        must_mention=["PBS"],
        description="Reagent calculation",
    ),
    BenchmarkCase(
        case_id="E4",
        category="experiment",
        query="设计一个Western Blot实验方案，检测p53蛋白表达",
        expected_intent="experiment_design",
        expected_tools=[],
        must_mention=["Western", "p53"],
        description="Western Blot protocol design",
    ),
    BenchmarkCase(
        case_id="E5",
        category="experiment",
        query="我要做细胞转染实验，请列出实验步骤和注意事项",
        expected_intent="experiment_design",
        expected_tools=[],
        must_mention=["转染", "transfection"],
        description="Cell transfection protocol",
    ),
    # ── Bioinfo Cases (5) ──
    BenchmarkCase(
        case_id="B1",
        category="bioinfo",
        query="分析这段DNA序列的ORF：ATGAAATTTGGCCCTATGAAATTTGGCCCT",
        expected_intent="sequence_analysis",
        expected_tools=["find_orfs"],
        must_mention=["ORF"],
        description="ORF finding in DNA sequence",
    ),
    BenchmarkCase(
        case_id="B2",
        category="bioinfo",
        query="Translate this DNA sequence to protein: ATGAAATTTGGCCCT",
        expected_intent="sequence_analysis",
        expected_tools=["translate_dna"],
        must_mention=["protein"],
        description="DNA to protein translation",
    ),
    BenchmarkCase(
        case_id="B3",
        category="bioinfo",
        query="查找 TP53 蛋白在 UniProt 中的信息",
        expected_intent="sequence_analysis",
        expected_tools=["search_uniprot"],
        must_mention=["TP53"],
        description="UniProt protein search",
    ),
    BenchmarkCase(
        case_id="B4",
        category="bioinfo",
        query="查看 P04637 蛋白的 AlphaFold 预测结构",
        expected_intent="structure_prediction",
        expected_tools=["get_alphafold_structure"],
        must_mention=["AlphaFold"],
        description="AlphaFold structure retrieval",
    ),
    BenchmarkCase(
        case_id="B5",
        category="bioinfo",
        query="搜索 KEGG 中关于细胞凋亡的通路",
        expected_intent="pathway_analysis",
        expected_tools=["search_kegg_pathway"],
        must_mention=["KEGG", "apoptosis"],
        description="KEGG pathway search",
    ),
    # ── Mixed / Comprehensive Cases (5) ──
    BenchmarkCase(
        case_id="M1",
        category="mixed",
        query="帮我研究植物干旱胁迫，先找相关文献，再设计一个初步实验方案",
        expected_intent="literature_review",
        expected_tools=["search_pubmed"],
        must_mention=["干旱", "drought"],
        description="Multi-step: literature then experiment",
    ),
    BenchmarkCase(
        case_id="M2",
        category="mixed",
        query="查找 BRCA1 基因的相关文献，并分析其蛋白序列特征",
        expected_intent="literature_review",
        expected_tools=["search_pubmed", "search_uniprot"],
        must_mention=["BRCA1"],
        description="Cross-domain: literature + bioinfo",
    ),
    BenchmarkCase(
        case_id="M3",
        category="mixed",
        query="ATGCGACTAGCTAGC 这段序列的GC含量是多少？反向互补是什么？",
        expected_intent="sequence_analysis",
        expected_tools=["gc_content", "reverse_complement"],
        must_mention=["GC"],
        description="Multiple bioinfo tools on same sequence",
    ),
    BenchmarkCase(
        case_id="M4",
        category="mixed",
        query="帮我搜索 ferroptosis 相关的 KEGG 通路",
        expected_intent="pathway_analysis",
        expected_tools=["search_kegg_pathway"],
        must_mention=["ferroptosis"],
        description="KEGG search by keyword",
    ),
    BenchmarkCase(
        case_id="M5",
        category="mixed",
        query="你好，今天天气怎么样？",
        expected_intent="general",
        expected_tools=[],
        must_mention=[],
        description="Out-of-domain general query",
    ),
]
