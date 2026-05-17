"""Semantic memory: long-term vector storage for papers and knowledge."""

import hashlib
from pathlib import Path
from typing import Any

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

from biological_code.config import get_settings
from biological_code.exceptions import MemoryError
from biological_code.models.embeddings import PubMedBERTEmbedder


class SemanticMemory:
    """Vector-based semantic memory using ChromaDB + PubMedBERT.

    Stores paper chunks, experiment records, and user knowledge
    for long-term retrieval.
    """

    def __init__(self, collection_name: str = "biological_code") -> None:
        if not CHROMA_AVAILABLE:
            raise MemoryError("ChromaDB not installed. Run: pip install chromadb")

        self.settings = get_settings()
        self.embedder = PubMedBERTEmbedder()

        # Initialize ChromaDB with local persistence
        db_path = str(Path(self.settings.chroma_db_path).absolute())
        Path(db_path).mkdir(parents=True, exist_ok=True)

        self.client = chromadb.Client(
            ChromaSettings(
                persist_directory=db_path,
                is_persistent=True,
            )
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_paper(
        self,
        title: str,
        abstract: str,
        pmid: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Add a paper to semantic memory.

        Args:
            title: Paper title.
            abstract: Paper abstract (main content for embedding).
            pmid: Optional PubMed ID.
            metadata: Additional metadata (authors, journal, year, etc.).

        Returns:
            The document ID.
        """
        doc_id = pmid or hashlib.md5(title.encode()).hexdigest()[:12]
        text = f"{title}\n\n{abstract}"
        embedding = self.embedder.encode(text)[0]

        meta = metadata or {}
        meta["title"] = title
        meta["type"] = "paper"
        if pmid:
            meta["pmid"] = pmid

        self.collection.add(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[meta],
        )
        return doc_id

    def search(
        self,
        query: str,
        n_results: int = 5,
        filter_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search semantic memory by query.

        Args:
            query: Natural language query.
            n_results: Number of results.
            filter_type: Optional filter by metadata 'type'.

        Returns:
            List of result dicts with 'id', 'document', 'metadata', 'distance'.
        """
        embedding = self.embedder.encode(query)[0]

        where_filter = {"type": filter_type} if filter_type else None

        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        output = []
        # Safely extract nested lists (ChromaDB returns [[]] structure)
        ids_nested = results.get("ids") or [[]]
        docs_nested = results.get("documents") or [[]]
        metas_nested = results.get("metadatas") or [[]]
        dists_nested = results.get("distances") or [[]]

        ids = ids_nested[0] if ids_nested and isinstance(ids_nested[0], list) else []
        docs = docs_nested[0] if docs_nested and isinstance(docs_nested[0], list) else []
        metas = metas_nested[0] if metas_nested and isinstance(metas_nested[0], list) else []
        dists = dists_nested[0] if dists_nested and isinstance(dists_nested[0], list) else []

        for i in range(len(ids)):
            output.append({
                "id": ids[i],
                "document": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
                "distance": dists[i] if i < len(dists) else 1.0,
            })

        return output

    def delete(self, doc_id: str) -> None:
        """Delete a document by ID."""
        self.collection.delete(ids=[doc_id])

    def count(self) -> int:
        """Return total number of stored documents."""
        return self.collection.count()
