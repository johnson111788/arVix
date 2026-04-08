"""
UMAP dimensionality reduction + hierarchical clustering + contour extraction.
L0 uses KMeans for predictable coarse clusters, L1/L2 use HDBSCAN for density-based fine clusters.
"""

import json
import numpy as np
from collections import defaultdict
from pathlib import Path
from scipy.interpolate import splprep, splev
from scipy.spatial import ConvexHull
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
import hdbscan
import umap

OUTPUT_DIR = Path(__file__).parent.parent.parent / "frontend" / "public" / "data"

L0_N_CLUSTERS = 12  # KMeans: predictable number of top-level clusters

# HDBSCAN levels for L1 and L2
HDBSCAN_LEVELS = [
    ("L1", 50),    # medium: 30-80 clusters
    ("L2", 20),    # fine: 100+ clusters
]

CLUSTER_LEVELS = [("L0", None)] + HDBSCAN_LEVELS

TIME_GRANULARITIES = ["all", "yearly", "quarterly", "monthly", "weekly"]


def run_umap(embeddings: np.ndarray, n_neighbors: int = 30, min_dist: float = 0.1, random_state: int = 42) -> np.ndarray:
    """Reduce embeddings to 2D with UMAP."""
    print(f"Running UMAP on {embeddings.shape[0]} points...")
    reducer = umap.UMAP(
        n_components=2,
        n_neighbors=n_neighbors,
        min_dist=min_dist,
        metric="cosine",
        random_state=random_state,
    )
    coords_2d = reducer.fit_transform(embeddings)

    # Normalize to 16:10 aspect ratio to fill widescreen displays
    # X: [-15, 15], Y: [-9.375, 9.375]
    for dim in range(2):
        lo, hi = coords_2d[:, dim].min(), coords_2d[:, dim].max()
        if dim == 0:  # X axis: wider
            coords_2d[:, dim] = (coords_2d[:, dim] - lo) / (hi - lo) * 30 - 15
        else:  # Y axis: narrower
            coords_2d[:, dim] = (coords_2d[:, dim] - lo) / (hi - lo) * 18.75 - 9.375

    print(f"UMAP done. Output shape: {coords_2d.shape}, range: [{coords_2d.min():.1f}, {coords_2d.max():.1f}]")
    return coords_2d


def run_hierarchical_clustering(coords_2d: np.ndarray) -> dict:
    """
    L0: KMeans with fixed k for predictable coarse clusters.
    L1, L2: HDBSCAN at different granularities.

    Returns:
        Dict mapping level name to cluster labels array.
    """
    results = {}

    # L0: KMeans
    print(f"Clustering L0 (KMeans k={L0_N_CLUSTERS})...")
    km = KMeans(n_clusters=L0_N_CLUSTERS, random_state=42, n_init=10)
    l0_labels = km.fit_predict(coords_2d)
    results["L0"] = l0_labels
    print(f"  L0: {L0_N_CLUSTERS} clusters")

    # L1, L2: HDBSCAN
    for level_name, min_size in HDBSCAN_LEVELS:
        print(f"Clustering {level_name} (min_cluster_size={min_size})...")
        clusterer = hdbscan.HDBSCAN(
            min_cluster_size=min_size,
            min_samples=5,
            cluster_selection_method="eom",
            prediction_data=True,
        )
        labels = clusterer.fit_predict(coords_2d)
        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        noise = (labels == -1).sum()
        print(f"  {level_name}: {n_clusters} clusters, {noise} noise points")
        results[level_name] = labels

    return results


def build_parent_mapping(coords_2d: np.ndarray, labels_by_level: dict) -> dict:
    """
    Build parent-child mapping between cluster levels.
    A child cluster's parent is the L(n-1) cluster that contains most of its points.
    """
    level_names = [name for name, _ in CLUSTER_LEVELS]
    parent_map = {}

    for i in range(1, len(level_names)):
        child_level = level_names[i]
        parent_level = level_names[i - 1]
        child_labels = labels_by_level[child_level]
        parent_labels = labels_by_level[parent_level]

        child_ids = set(child_labels)
        child_ids.discard(-1)

        for cid in child_ids:
            mask = child_labels == cid
            parent_votes = parent_labels[mask]
            parent_votes = parent_votes[parent_votes != -1]
            if len(parent_votes) > 0:
                parent_id = int(np.bincount(parent_votes.astype(int)).argmax())
                parent_map[(child_level, int(cid))] = parent_id

    return parent_map


def extract_contour(points_2d: np.ndarray, padding: float = 0.3) -> list:
    """
    Extract contour boundary using convex hull + B-spline smoothing.
    Produces smooth, organic shapes that follow actual paper distribution.

    Returns:
        List containing one contour path (list of [x, y] points).
    """
    if len(points_2d) < 3:
        return []

    try:
        hull = ConvexHull(points_2d)
    except Exception:
        return []

    hull_points = points_2d[hull.vertices]
    centroid = hull_points.mean(axis=0)

    # Expand outward from centroid by padding amount
    directions = hull_points - centroid
    distances = np.linalg.norm(directions, axis=1, keepdims=True)
    distances = np.maximum(distances, 1e-6)
    padded = hull_points + directions / distances * padding

    # B-spline smoothing for organic curves
    n = len(padded)
    if n < 4:
        # Too few points for spline, use simple path
        path = [[round(float(x), 3), round(float(y), 3)] for x, y in padded]
        path.append(path[0])
        return [path]

    try:
        # Close the curve by appending the first point
        closed = np.vstack([padded, padded[0]])
        tck, u = splprep([closed[:, 0], closed[:, 1]], s=0.5, per=True, k=3)
        # Sample smooth curve
        n_samples = max(40, n * 3)
        u_new = np.linspace(0, 1, n_samples)
        smooth_x, smooth_y = splev(u_new, tck)

        path = [[round(float(x), 3), round(float(y), 3)] for x, y in zip(smooth_x, smooth_y)]
        path.append(path[0])  # close
        return [path]
    except Exception:
        # Fallback: simple smoothed hull
        path = [[round(float(x), 3), round(float(y), 3)] for x, y in padded]
        path.append(path[0])
        return [path]


def name_clusters(papers: list[dict], labels: np.ndarray) -> dict:
    """
    Auto-name clusters using TF-IDF on paper titles.

    Returns:
        Dict mapping cluster_id to name string.
    """
    cluster_ids = set(labels)
    cluster_ids.discard(-1)

    if not cluster_ids:
        return {}

    # Build one "document" per cluster from titles
    cluster_docs = {}
    for cid in sorted(cluster_ids):
        mask = labels == cid
        indices = np.where(mask)[0]
        titles = [papers[i]["title"] for i in indices if i < len(papers)]
        cluster_docs[int(cid)] = " ".join(titles)

    all_docs = [cluster_docs[cid] for cid in sorted(cluster_docs.keys())]
    cid_order = sorted(cluster_docs.keys())

    tfidf = TfidfVectorizer(
        max_features=5000,
        stop_words="english",
        ngram_range=(1, 2),
        max_df=0.8,
    )
    matrix = tfidf.fit_transform(all_docs)
    feature_names = tfidf.get_feature_names_out()

    names = {}
    for idx, cid in enumerate(cid_order):
        scores = matrix[idx].toarray().flatten()
        top_indices = scores.argsort()[-3:][::-1]
        top_terms = [feature_names[i] for i in top_indices]
        # Capitalize and join top 2 terms
        name = " / ".join(t.title() for t in top_terms[:2])
        names[cid] = name

    return names


def assign_time_bucket(date_str: str, granularity: str) -> str:
    """Convert a date string to a time bucket key."""
    from datetime import datetime
    dt = datetime.strptime(date_str, "%Y-%m-%d")

    if granularity == "all":
        return "all"
    elif granularity == "yearly":
        return str(dt.year)
    elif granularity == "quarterly":
        q = (dt.month - 1) // 3 + 1
        return f"{dt.year}-Q{q}"
    elif granularity == "monthly":
        return f"{dt.year}-{dt.month:02d}"
    elif granularity == "weekly":
        iso = dt.isocalendar()
        return f"{iso[0]}-W{iso[1]:02d}"
    else:
        raise ValueError(f"Unknown granularity: {granularity}")


def generate_output(
    papers: list[dict],
    coords_2d: np.ndarray,
    labels_by_level: dict,
    parent_map: dict,
) -> None:
    """
    Generate all output JSON files organized by time granularity.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Build paper index with coordinates
    paper_index = []
    for i, p in enumerate(papers):
        entry = {
            "id": p["id"],
            "title": p["title"],
            "authors": p["authors"][:5],
            "published": p["published"],
            "primary_category": p["primary_category"],
            "url": p["url"],
            "x": round(float(coords_2d[i, 0]), 4),
            "y": round(float(coords_2d[i, 1]), 4),
        }
        for level_name, _ in CLUSTER_LEVELS:
            entry[level_name] = int(labels_by_level[level_name][i])
        paper_index.append(entry)

    # Name clusters at each level
    cluster_names = {}
    for level_name, _ in CLUSTER_LEVELS:
        cluster_names[level_name] = name_clusters(papers, labels_by_level[level_name])
        print(f"\n{level_name} cluster names:")
        for cid, name in sorted(cluster_names[level_name].items()):
            count = (labels_by_level[level_name] == cid).sum()
            print(f"  {cid}: {name} ({count} papers)")

    # Assign colors to L0 clusters, children inherit parent's hue
    l0_ids = sorted(set(labels_by_level["L0"]) - {-1})
    l0_colors = {}
    for idx, cid in enumerate(l0_ids):
        l0_colors[cid] = {
            "hue": int((idx / max(len(l0_ids), 1)) * 360),
            "sat": 30,
            "lit": 70,
        }

    # Generate per-granularity data
    for granularity in TIME_GRANULARITIES:
        print(f"\nGenerating {granularity} data...")
        gran_dir = OUTPUT_DIR / granularity
        gran_dir.mkdir(parents=True, exist_ok=True)

        # Group papers by time bucket
        buckets = defaultdict(list)
        for i, p in enumerate(paper_index):
            bucket = assign_time_bucket(p["published"], granularity)
            buckets[bucket].append(i)

        for bucket_key, paper_indices in sorted(buckets.items()):
            bucket_coords = coords_2d[paper_indices]
            bucket_papers = [paper_index[i] for i in paper_indices]

            bucket_data = {
                "period": bucket_key,
                "granularity": granularity,
                "paper_count": len(paper_indices),
                "clusters": {},
            }

            for level_name, _ in CLUSTER_LEVELS:
                bucket_labels = labels_by_level[level_name][paper_indices]
                cluster_ids = sorted(set(bucket_labels) - {-1})

                level_clusters = []
                for cid in cluster_ids:
                    mask = bucket_labels == cid
                    if mask.sum() < 3:
                        continue

                    cluster_points = bucket_coords[mask]
                    center = cluster_points.mean(axis=0)
                    contour = extract_contour(cluster_points)

                    # Determine color from L0 parent
                    if level_name == "L0":
                        color_info = l0_colors.get(cid, {"hue": 0, "sat": 30, "lit": 70})
                    else:
                        parent_id = parent_map.get((level_name, cid))
                        if parent_id is not None and level_name == "L1":
                            color_info = l0_colors.get(parent_id, {"hue": 0, "sat": 30, "lit": 70})
                            color_info = {**color_info, "lit": 65}
                        elif parent_id is not None and level_name == "L2":
                            l0_parent = parent_map.get(("L1", parent_id))
                            color_info = l0_colors.get(l0_parent, {"hue": 0, "sat": 30, "lit": 70})
                            color_info = {**color_info, "lit": 60}
                        else:
                            color_info = {"hue": 0, "sat": 30, "lit": 70}

                    cluster_entry = {
                        "id": int(cid),
                        "label": cluster_names[level_name].get(cid, f"Cluster {cid}"),
                        "color": f"hsl({color_info['hue']}, {color_info['sat']}%, {color_info['lit']}%)",
                        "center": [round(float(center[0]), 4), round(float(center[1]), 4)],
                        "contour": contour,
                        "paper_count": int(mask.sum()),
                    }

                    if level_name != "L0":
                        parent_id = parent_map.get((level_name, cid))
                        if parent_id is not None:
                            cluster_entry["parent"] = parent_id

                    level_clusters.append(cluster_entry)

                bucket_data["clusters"][level_name] = level_clusters

            # Save papers for this bucket (minimal data to keep file small)
            bucket_data["papers"] = [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "x": p["x"],
                    "y": p["y"],
                    "L0": p["L0"],
                    "L1": p["L1"],
                    "L2": p["L2"],
                }
                for p in bucket_papers
            ]

            out_path = gran_dir / f"{bucket_key}.json"
            with open(out_path, "w") as f:
                json.dump(bucket_data, f)

        print(f"  Generated {len(buckets)} {granularity} files")

    # Save global metadata
    meta = {
        "categories": ["cs.AI", "cs.CV", "cs.CL", "cs.LG", "cs.RO"],
        "total_papers": len(papers),
        "granularities": TIME_GRANULARITIES,
        "cluster_levels": [name for name, _ in CLUSTER_LEVELS],
        "cluster_names": {
            level: {str(k): v for k, v in names.items()}
            for level, names in cluster_names.items()
        },
        "l0_colors": {str(k): v for k, v in l0_colors.items()},
        "time_buckets": {
            gran: sorted(
                set(
                    assign_time_bucket(p["published"], gran) for p in papers
                )
            )
            for gran in TIME_GRANULARITIES
        },
        "coord_bounds": {
            "x_min": round(float(coords_2d[:, 0].min()), 4),
            "x_max": round(float(coords_2d[:, 0].max()), 4),
            "y_min": round(float(coords_2d[:, 1].min()), 4),
            "y_max": round(float(coords_2d[:, 1].max()), 4),
        },
    }

    with open(OUTPUT_DIR / "meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    print(f"\nSaved metadata to {OUTPUT_DIR / 'meta.json'}")


if __name__ == "__main__":
    from fetch_arxiv import load_papers
    from embed import load_embeddings

    papers = load_papers()
    embeddings, paper_ids = load_embeddings()

    id_to_paper = {p["id"]: p for p in papers}
    aligned_papers = [id_to_paper[pid] for pid in paper_ids if pid in id_to_paper]

    coords_2d = run_umap(embeddings)
    labels_by_level = run_hierarchical_clustering(coords_2d)
    parent_map = build_parent_mapping(coords_2d, labels_by_level)
    generate_output(aligned_papers, coords_2d, labels_by_level, parent_map)
