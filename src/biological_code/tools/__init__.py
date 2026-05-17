"""Biological tools and tool registry.

Importing this module triggers registration of all tools via @bio_tool decorators.
"""

from biological_code.tools.registry import bio_tool, get_registry

# Side-effect imports: trigger @bio_tool decorators to register tools
from biological_code.tools import ncbi
from biological_code.tools import uniprot
from biological_code.tools import alphafold
from biological_code.tools import kegg
from biological_code.tools import blast
from biological_code.tools import pdf_parser
from biological_code.tools import caj_parser
from biological_code.tools.local import biopython_tools

__all__ = ["bio_tool", "get_registry"]
