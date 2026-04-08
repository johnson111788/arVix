"""
Fetch papers from arxiv API for specified categories and date ranges.
Outputs raw paper metadata as JSON.
"""

import arxiv
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from tqdm import tqdm

CATEGORIES = ["cs.AI", "cs.CV", "cs.CL", "cs.LG", "cs.RO"]

RAW_DATA_DIR = Path(__file__).parent.parent / "raw_data"


def fetch_papers(
    categories: list[str] = CATEGORIES,
    start_date: str | None = None,
    end_date: str | None = None,
    max_results_per_category: int = 5000,
) -> list[dict]:
    """
    Fetch papers from arxiv for given categories and date range.

    Args:
        categories: List of arxiv category strings.
        start_date: ISO format date string (YYYY-MM-DD). Defaults to 6 months ago.
        end_date: ISO format date string (YYYY-MM-DD). Defaults to today.
        max_results_per_category: Max papers to fetch per category.

    Returns:
        List of paper dicts with id, title, abstract, authors, categories, published.
    """
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if start_date is None:
        start_date = (datetime.now() - timedelta(days=180)).strftime("%Y-%m-%d")

    # Convert to datetime for comparison
    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    all_papers = {}  # keyed by arxiv id to deduplicate

    for cat in categories:
        print(f"Fetching {cat} papers from {start_date} to {end_date}...")

        # arxiv API query: category and date range
        # Use submittedDate range to avoid fetching papers outside our window
        start_fmt = start_date.replace("-", "")
        end_fmt = end_date.replace("-", "")
        query = f"cat:{cat} AND submittedDate:[{start_fmt}0000 TO {end_fmt}2359]"

        client = arxiv.Client(
            page_size=200,
            delay_seconds=3.0,
            num_retries=5,
        )

        search = arxiv.Search(
            query=query,
            max_results=max_results_per_category,
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )

        count = 0
        stop_early = False

        for result in tqdm(
            client.results(search),
            total=max_results_per_category,
            desc=cat,
        ):
            pub_date = result.published.replace(tzinfo=None)

            # Skip papers newer than end_date
            if pub_date > end_dt:
                continue

            # Stop if we've gone past start_date
            if pub_date < start_dt:
                stop_early = True
                break

            paper_id = result.entry_id.split("/")[-1]

            if paper_id not in all_papers:
                all_papers[paper_id] = {
                    "id": paper_id,
                    "title": result.title.replace("\n", " ").strip(),
                    "abstract": result.summary.replace("\n", " ").strip(),
                    "authors": [a.name for a in result.authors[:10]],
                    "categories": [c for c in result.categories],
                    "primary_category": result.primary_category,
                    "published": pub_date.strftime("%Y-%m-%d"),
                    "url": result.entry_id,
                }
                count += 1

        print(f"  Got {count} new papers from {cat}" + (" (reached start_date)" if stop_early else ""))

    papers = list(all_papers.values())
    print(f"\nTotal unique papers: {len(papers)}")
    return papers


def save_papers(papers: list[dict], filename: str = "papers.json"):
    """Save papers to JSON file."""
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RAW_DATA_DIR / filename
    with open(output_path, "w") as f:
        json.dump(papers, f, indent=2)
    print(f"Saved {len(papers)} papers to {output_path}")
    return output_path


def load_papers(filename: str = "papers.json") -> list[dict]:
    """Load papers from JSON file."""
    path = RAW_DATA_DIR / filename
    with open(path) as f:
        return json.load(f)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Fetch arxiv papers")
    parser.add_argument("--start", type=str, default=None, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", type=str, default=None, help="End date (YYYY-MM-DD)")
    parser.add_argument("--max-per-cat", type=int, default=5000)
    parser.add_argument("--output", type=str, default="papers.json")
    args = parser.parse_args()

    papers = fetch_papers(
        start_date=args.start,
        end_date=args.end,
        max_results_per_category=args.max_per_cat,
    )
    save_papers(papers, args.output)
