#!/usr/bin/env python3
"""
Regenerate frontend JSON output without re-running UMAP/clustering.
Reads cached coords + labels from a numpy checkpoint, then calls generate_output.
"""
import argparse
import numpy as np
import json
from pathlib import Path
from src.fetch_arxiv import load_papers
from src.embed import load_embeddings
from src.cluster import (
    run_umap,
    run_hierarchical_clustering,
    build_parent_mapping,
    generate_output,
)

CACHE_DIR = Path(__file__).parent / "cache"


def save_cache(coords_2d, labels_by_level, parent_map):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.save(CACHE_DIR / "coords_2d.npy", coords_2d)
    for level, labels in labels_by_level.items():
        np.save(CACHE_DIR / f"labels_{level}.npy", labels)
    with open(CACHE_DIR / "parent_map.json", "w") as f:
        json.dump({f"{k[0]}|{k[1]}": v for k, v in parent_map.items()}, f)
    print(f"Saved cache to {CACHE_DIR}")


def load_cache():
    coords_2d = np.load(CACHE_DIR / "coords_2d.npy")
    labels_by_level = {}
    for p in CACHE_DIR.glob("labels_*.npy"):
        level = p.stem.replace("labels_", "")
        labels_by_level[level] = np.load(p)
    with open(CACHE_DIR / "parent_map.json") as f:
        raw = json.load(f)
    parent_map = {(k.split("|")[0], int(k.split("|")[1])): v for k, v in raw.items()}
    print(f"Loaded cache: coords {coords_2d.shape}, levels {list(labels_by_level.keys())}")
    return coords_2d, labels_by_level, parent_map


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--papers", default="papers_full.json")
    parser.add_argument("--embeddings", default="embeddings_full")
    parser.add_argument("--recompute", action="store_true", help="Re-run UMAP + clustering")
    args = parser.parse_args()

    papers = load_papers(args.papers)
    embeddings, paper_ids = load_embeddings(args.embeddings)
    id_to_paper = {p["id"]: p for p in papers}
    papers = [id_to_paper[pid] for pid in paper_ids if pid in id_to_paper]
    print(f"Aligned {len(papers)} papers")

    if args.recompute or not CACHE_DIR.exists():
        print("Running UMAP + clustering...")
        coords_2d = run_umap(embeddings)
        labels_by_level = run_hierarchical_clustering(coords_2d)
        parent_map = build_parent_mapping(coords_2d, labels_by_level)
        save_cache(coords_2d, labels_by_level, parent_map)
    else:
        coords_2d, labels_by_level, parent_map = load_cache()

    generate_output(papers, coords_2d, labels_by_level, parent_map)
