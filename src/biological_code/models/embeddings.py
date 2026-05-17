"""Local embedding model using PubMedBERT (CPU-friendly)."""

from pathlib import Path
from typing import TYPE_CHECKING

from biological_code.config import get_settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

DEFAULT_EMBED_MODEL = "microsoft/BiomedNLP-PubMedBERT-base-uncased-abstract"


class PubMedBERTEmbedder:
    """Lightweight embedder for biomedical text.

    Runs entirely on CPU. 110M parameters, ~400MB download.
    Ideal for local paper indexing and semantic search.
    """

    _instance: "PubMedBERTEmbedder | None" = None
    _model: "SentenceTransformer | None" = None

    def __new__(cls) -> "PubMedBERTEmbedder":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _load_model(self) -> "SentenceTransformer":
        """Lazy-load the embedding model."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            settings = get_settings()
            cache_dir = Path(settings.data_dir / "models")
            cache_dir.mkdir(parents=True, exist_ok=True)

            self._model = SentenceTransformer(
                DEFAULT_EMBED_MODEL,
                cache_folder=str(cache_dir),
                device="cpu",
            )
        return self._model

    def encode(self, texts: str | list[str]) -> list[list[float]]:
        """Encode text(s) into dense vectors.

        Args:
            texts: Single text or list of texts to embed.

        Returns:
            List of embedding vectors (768 dimensions for PubMedBERT).
        """
        model = self._load_model()
        if isinstance(texts, str):
            texts = [texts]
        embeddings = model.encode(texts, show_progress_bar=False)
        return embeddings.tolist()

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return 768
