#!/usr/bin/env python3
"""
Full pipeline: fetch → embed → cluster → generate frontend data.
"""

import argparse
from src.fetch_arxiv import fetch_papers, save_papers, load_papers
from src.embed import embed_papers, save_embeddings, load_embeddings
from src.cluster import (
    run_umap,
    run_hierarchical_clustering,
    build_parent_mapping,
    generate_output,
)


def main():
    parser = argparse.ArgumentParser(description="arVix data pipeline")
    parser.add_argument("--start", type=str, default=None, help="Start date YYYY-MM-DD")
    parser.add_argument("--end", type=str, default=None, help="End date YYYY-MM-DD")
    parser.add_argument("--max-per-cat", type=int, default=5000)
    parser.add_argument("--skip-fetch", action="store_true", help="Skip fetching, use cached papers")
    parser.add_argument("--skip-embed", action="store_true", help="Skip embedding, use cached embeddings")
    args = parser.parse_args()

    # Step 1: Fetch papers
    if not args.skip_fetch:
        print("=" * 60)
        print("STEP 1: Fetching papers from arxiv")
        print("=" * 60)
        papers = fetch_papers(
            start_date=args.start,
            end_date=args.end,
            max_results_per_category=args.max_per_cat,
        )
        save_papers(papers)
    else:
        print("Skipping fetch, loading cached papers...")
        papers = load_papers()

    # Step 2: Embed papers
    if not args.skip_embed:
        print("\n" + "=" * 60)
        print("STEP 2: Embedding papers")
        print("=" * 60)
        embeddings = embed_papers(papers)
        paper_ids = [p["id"] for p in papers]
        save_embeddings(embeddings, paper_ids)
    else:
        print("Skipping embedding, loading cached embeddings...")
        embeddings, paper_ids = load_embeddings()
        # Re-align papers with embeddings
        id_to_paper = {p["id"]: p for p in papers}
        papers = [id_to_paper[pid] for pid in paper_ids if pid in id_to_paper]

    # Step 3: UMAP + Clustering + Output
    print("\n" + "=" * 60)
    print("STEP 3: UMAP + Clustering + Contour generation")
    print("=" * 60)
    coords_2d = run_umap(embeddings)
    labels_by_level = run_hierarchical_clustering(coords_2d)
    parent_map = build_parent_mapping(coords_2d, labels_by_level)
    generate_output(papers, coords_2d, labels_by_level, parent_map)

    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
