"""LLM model clients and embeddings."""

from biological_code.models.deepseek import DeepSeekClient

__all__ = ["DeepSeekClient", "PubMedBERTEmbedder"]


def __getattr__(name: str):
    if name == "PubMedBERTEmbedder":
        from biological_code.models.embeddings import PubMedBERTEmbedder
        return PubMedBERTEmbedder
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
