"""
Fetch papers from arxiv API for specified categories and date ranges.
Splits large queries into monthly chunks to stay under arxiv's 10K offset limit.
Saves progress incrementally so it can resume after failures.
"""

import arxiv
import json
import time
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from pathlib import Path
from tqdm import tqdm

CATEGORIES = ["cs.AI", "cs.CV", "cs.CL", "cs.LG", "cs.RO"]

RAW_DATA_DIR = Path(__file__).parent.parent / "raw_data"

MAX_PER_CHUNK = 9999  # arxiv API 500s beyond ~10K offset


def _generate_monthly_chunks(start_dt: datetime, end_dt: datetime) -> list[tuple[str, str]]:
    """Split a date range into monthly chunks."""
    chunks = []
    cursor = start_dt
    while cursor < end_dt:
        chunk_end = min(cursor + relativedelta(months=1) - timedelta(days=1), end_dt)
        chunks.append((cursor.strftime("%Y-%m-%d"), chunk_end.strftime("%Y-%m-%d")))
        cursor = cursor + relativedelta(months=1)
    return chunks


def _fetch_chunk(cat: str, chunk_start: str, chunk_end: str, all_papers: dict, max_retries: int = 5) -> int:
    """Fetch one category × one month chunk. Returns count of new papers added."""
    start_fmt = chunk_start.replace("-", "")
    end_fmt = chunk_end.replace("-", "")
    query = f"cat:{cat} AND submittedDate:[{start_fmt}0000 TO {end_fmt}2359]"

    client = arxiv.Client(
        page_size=200,
        delay_seconds=3.0,
        num_retries=5,
    )

    search = arxiv.Search(
        query=query,
        max_results=MAX_PER_CHUNK,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )

    count = 0
    retries = 0

    while True:
        try:
            for result in client.results(search):
                paper_id = result.entry_id.split("/")[-1]
                if paper_id not in all_papers:
                    pub_date = result.published.replace(tzinfo=None)
                    all_papers[paper_id] = {
                        "id": paper_id,
                        "title": result.title.replace("\n", " ").strip(),
                        "abstract": result.summary.replace("\n", " ").strip(),
                        "authors": [a.name for a in result.authors],
                        "categories": [c for c in result.categories],
                        "primary_category": result.primary_category,
                        "published": pub_date.strftime("%Y-%m-%d"),
                        "updated": result.updated.replace(tzinfo=None).strftime("%Y-%m-%d"),
                        "url": result.entry_id,
                        "pdf_url": result.pdf_url,
                        "comment": (result.comment or "").replace("\n", " ").strip(),
                        "doi": result.doi,
                        "journal_ref": result.journal_ref,
                    }
                    count += 1
            break  # success
        except Exception as e:
            retries += 1
            if retries > max_retries:
                print(f"\n  FAILED after {max_retries} retries: {e}")
                break
            wait = min(30 * retries, 120)
            print(f"\n  Error: {e}. Retry {retries}/{max_retries} in {wait}s...")
            time.sleep(wait)

    return count


def fetch_papers(
    categories: list[str] = CATEGORIES,
    start_date: str | None = None,
    end_date: str | None = None,
    checkpoint_file: str = "checkpoint.json",
) -> list[dict]:
    """
    Fetch papers from arxiv, splitting into monthly chunks per category.
    Saves progress after each chunk so it can resume on failure.
    """
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if start_date is None:
        start_date = (datetime.now() - timedelta(days=180)).strftime("%Y-%m-%d")

    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    chunks = _generate_monthly_chunks(start_dt, end_dt)
    print(f"Date range: {start_date} to {end_date} → {len(chunks)} monthly chunks")
    print(f"Categories: {categories}")

    # Try to resume from checkpoint
    checkpoint_path = RAW_DATA_DIR / checkpoint_file
    all_papers = {}
    completed = set()

    if checkpoint_path.exists():
        print(f"Resuming from checkpoint {checkpoint_path}...")
        with open(checkpoint_path) as f:
            cp = json.load(f)
        all_papers = {p["id"]: p for p in cp.get("papers", [])}
        completed = set(cp.get("completed_chunks", []))
        print(f"  Loaded {len(all_papers)} papers, {len(completed)} chunks completed")

    # Build list of (cat, chunk_start, chunk_end) tasks
    tasks = []
    for cat in categories:
        for chunk_start, chunk_end in chunks:
            key = f"{cat}|{chunk_start}|{chunk_end}"
            if key not in completed:
                tasks.append((cat, chunk_start, chunk_end, key))

    print(f"Remaining tasks: {len(tasks)} (of {len(categories) * len(chunks)} total)\n")

    for i, (cat, chunk_start, chunk_end, key) in enumerate(tqdm(tasks, desc="Overall")):
        tqdm.write(f"[{i+1}/{len(tasks)}] {cat} {chunk_start} → {chunk_end}")
        count = _fetch_chunk(cat, chunk_start, chunk_end, all_papers)
        tqdm.write(f"  +{count} papers (total: {len(all_papers)})")

        completed.add(key)

        # Save checkpoint every 5 chunks
        if (i + 1) % 5 == 0 or i == len(tasks) - 1:
            _save_checkpoint(checkpoint_path, all_papers, completed)

    papers = list(all_papers.values())
    print(f"\nTotal unique papers: {len(papers)}")

    # Clean up checkpoint on success
    if checkpoint_path.exists():
        checkpoint_path.unlink()
        print("Checkpoint removed (completed successfully)")

    return papers


def _save_checkpoint(path: Path, all_papers: dict, completed: set):
    """Save progress to checkpoint file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump({
            "papers": list(all_papers.values()),
            "completed_chunks": list(completed),
        }, f)


def save_papers(papers: list[dict], filename: str = "papers.json"):
    """Save papers to JSON file."""
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RAW_DATA_DIR / filename
    with open(output_path, "w") as f:
        json.dump(papers, f)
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
    parser.add_argument("--output", type=str, default="papers.json")
    args = parser.parse_args()

    papers = fetch_papers(start_date=args.start, end_date=args.end)
    save_papers(papers, args.output)
