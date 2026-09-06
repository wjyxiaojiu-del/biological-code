"""Tools layer for Horticulture Code — @hort_tool registry + specialized tools."""

from biological_code.tools.registry import (
    get_registry,
    hort_tool,
    bio_tool,  # backward compat
)

from biological_code.tools.horticulture import (
    search_crop_info,
    compare_cultivars,
    search_crop_disease,
    list_supported_crops,
)

__all__ = [
    "hort_tool",
    "bio_tool",
    "get_registry",
    "search_crop_info",
    "compare_cultivars",
    "search_crop_disease",
    "list_supported_crops",
]
