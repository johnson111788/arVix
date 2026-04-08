"""
Embed paper titles + abstracts using sentence-transformers.
Outputs numpy array of embeddings.
"""

import json
import numpy as np
from pathlib import Path
from sentence_transformers import SentenceTransformer

EMBEDDINGS_DIR = Path(__file__).parent.parent / "embeddings"
MODEL_NAME = "BAAI/bge-large-en-v1.5"


def embed_papers(
    papers: list[dict],
    model_name: str = MODEL_NAME,
    batch_size: int = 256,
) -> np.ndarray:
    """
    Embed papers using title + abstract concatenation.

    Args:
        papers: List of paper dicts with 'title' and 'abstract' keys.
        model_name: HuggingFace model name for sentence-transformers.
        batch_size: Batch size for encoding.

    Returns:
        np.ndarray of shape (n_papers, embedding_dim)
    """
    print(f"Loading model {model_name}...")
    model = SentenceTransformer(model_name)

    # BGE models recommend "Represent this sentence: " prefix for retrieval
    texts = [
        f"{p['title']}. {p['abstract'][:512]}"
        for p in papers
    ]

    print(f"Embedding {len(texts)} papers (batch_size={batch_size})...")
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=True,
        normalize_embeddings=True,
    )

    print(f"Embeddings shape: {embeddings.shape}")
    return embeddings


def save_embeddings(embeddings: np.ndarray, paper_ids: list[str], filename: str = "embeddings"):
    """Save embeddings and corresponding paper IDs."""
    EMBEDDINGS_DIR.mkdir(parents=True, exist_ok=True)
    np.save(EMBEDDINGS_DIR / f"{filename}.npy", embeddings)
    with open(EMBEDDINGS_DIR / f"{filename}_ids.json", "w") as f:
        json.dump(paper_ids, f)
    print(f"Saved embeddings to {EMBEDDINGS_DIR / filename}.npy")


def load_embeddings(filename: str = "embeddings"):
    """Load embeddings and paper IDs."""
    embeddings = np.load(EMBEDDINGS_DIR / f"{filename}.npy")
    with open(EMBEDDINGS_DIR / f"{filename}_ids.json") as f:
        paper_ids = json.load(f)
    return embeddings, paper_ids


if __name__ == "__main__":
    from fetch_arxiv import load_papers

    papers = load_papers()
    embeddings = embed_papers(papers)
    paper_ids = [p["id"] for p in papers]
    save_embeddings(embeddings, paper_ids)
