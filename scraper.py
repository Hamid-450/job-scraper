"""
Job Scraper — a beginner-friendly web scraping project.

Target site: https://realpython.github.io/fake-jobs/
This is a website built specifically for practicing web scraping. It is safe
and legal to scrape (no anti-bot protection, no restrictive terms of service).

What this script does
---------------------
1. Downloads the main page that lists ~100 fake job postings.
2. For every job, it follows the link to that job's own detail page
   (this is "two-level scraping" — one request per job).
3. Extracts clean, structured data: title, company, location, date, description, url.
4. Saves everything to BOTH a CSV file and a small SQLite database.

Reliability / data-quality features (why this is more than a toy script)
------------------------------------------------------------------------
- Custom User-Agent header + a timeout on every request.
- Automatic retry (a few attempts) when a request fails.
- A polite pause between requests so we don't hammer the server.
- try/except around each job, so one broken page can't crash the whole run.
- Data cleaning: whitespace is stripped and missing fields become "N/A".
- Deduplication before saving.
- Progress logging so you can see what is happening.

Run it with:  python scraper.py
"""

import csv
import logging
import sqlite3
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Configuration — everything you might want to tweak lives here.
# ---------------------------------------------------------------------------
BASE_URL = "https://realpython.github.io/fake-jobs/"

# Pretending to be a normal browser is polite and avoids some simple blocks.
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36 "
        "(job-scraper; educational project)"
    )
}

REQUEST_TIMEOUT = 15      # seconds to wait before giving up on a request
MAX_RETRIES = 3           # how many times to retry a failed request
DELAY_BETWEEN_REQUESTS = 0.5  # seconds to wait between requests (be polite!)

OUTPUT_DIR = Path(__file__).parent / "output"
CSV_PATH = OUTPUT_DIR / "jobs.csv"
DB_PATH = OUTPUT_DIR / "jobs.db"

# Set up simple, readable logging.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("job-scraper")


# ---------------------------------------------------------------------------
# Networking — one helper that fetches a page reliably.
# ---------------------------------------------------------------------------
def fetch(url):
    """Download a page and return its HTML text.

    Retries a few times on failure. Returns None if every attempt fails,
    so the caller can decide to skip that page instead of crashing.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()  # raise an error for HTTP 4xx / 5xx
            return response.text
        except requests.RequestException as error:
            log.warning("Attempt %d/%d failed for %s (%s)",
                        attempt, MAX_RETRIES, url, error)
            time.sleep(1)  # short wait before retrying
    log.error("Giving up on %s after %d attempts", url, MAX_RETRIES)
    return None


# ---------------------------------------------------------------------------
# Small cleaning helpers.
# ---------------------------------------------------------------------------
def clean(text):
    """Trim whitespace; return 'N/A' when there is nothing useful."""
    if not text:
        return "N/A"
    return " ".join(text.split())  # collapses newlines / double spaces


def strip_prefix(text, prefix):
    """Remove a leading label like 'Location:' or 'Posted:' if present."""
    if text.startswith(prefix):
        text = text[len(prefix):].strip()
    return text or "N/A"


# ---------------------------------------------------------------------------
# Parsing — turn HTML into Python data.
# ---------------------------------------------------------------------------
def parse_job_links(list_html):
    """From the main list page, return a list of detail-page URLs."""
    soup = BeautifulSoup(list_html, "html.parser")
    links = []
    # Each job card has an "Apply" footer with two links; the second is the
    # detail page ("Learn"). We grab the one that points to /jobs/.
    for anchor in soup.select("a"):
        href = anchor.get("href", "")
        if "/jobs/" in href and href.endswith(".html"):
            links.append(href)
    # Remove duplicates while keeping the original order.
    unique_links = list(dict.fromkeys(links))
    log.info("Found %d job links on the list page", len(unique_links))
    return unique_links


def parse_job_detail(detail_html, url):
    """From a single job's detail page, return a dict of clean fields."""
    soup = BeautifulSoup(detail_html, "html.parser")

    # Note: the page has two <h1 class="title"> elements. The first ("is-1")
    # is just the site's brand header ("Fake Python"); the real job title is
    # the second one ("is-2"), so we target that class specifically.
    title = soup.select_one("h1.title.is-2")
    company = soup.select_one("h2.company")
    location = soup.select_one("#location")
    date = soup.select_one("#date")
    # The description is the first <p> inside the content block.
    description = soup.select_one(".content p")

    return {
        "title": clean(title.get_text() if title else ""),
        "company": clean(company.get_text() if company else ""),
        # Strip the "Location:" / "Posted:" label prefixes for cleaner data.
        "location": strip_prefix(clean(location.get_text() if location else ""), "Location:"),
        "date": strip_prefix(clean(date.get_text() if date else ""), "Posted:"),
        "description": clean(description.get_text() if description else ""),
        "url": url,
    }


# ---------------------------------------------------------------------------
# Saving — CSV and SQLite.
# ---------------------------------------------------------------------------
def save_to_csv(jobs, path):
    """Write the list of job dicts to a CSV file."""
    fieldnames = ["title", "company", "location", "date", "description", "url"]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(jobs)
    log.info("Saved %d jobs to %s", len(jobs), path)


def save_to_sqlite(jobs, path):
    """Write the list of job dicts to a SQLite database table."""
    connection = sqlite3.connect(path)
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT,
            company     TEXT,
            location    TEXT,
            date        TEXT,
            description TEXT,
            url         TEXT UNIQUE
        )
        """
    )
    # Start fresh each run so re-running doesn't pile up duplicates.
    cursor.execute("DELETE FROM jobs")
    cursor.executemany(
        """
        INSERT OR IGNORE INTO jobs
            (title, company, location, date, description, url)
        VALUES
            (:title, :company, :location, :date, :description, :url)
        """,
        jobs,
    )
    connection.commit()
    connection.close()
    log.info("Saved %d jobs to %s", len(jobs), path)


# ---------------------------------------------------------------------------
# Main flow — tie everything together.
# ---------------------------------------------------------------------------
def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    log.info("Starting scrape of %s", BASE_URL)

    # Step 1: get the list page.
    list_html = fetch(BASE_URL)
    if list_html is None:
        log.error("Could not download the main list page. Exiting.")
        return

    # Step 2: collect all job detail links.
    job_links = parse_job_links(list_html)

    # Step 3: visit each detail page and extract the data.
    jobs = []
    seen_urls = set()  # for deduplication
    for index, link in enumerate(job_links, start=1):
        if link in seen_urls:
            continue
        seen_urls.add(link)

        log.info("[%d/%d] Fetching %s", index, len(job_links), link)
        detail_html = fetch(link)
        if detail_html is None:
            continue  # skip this one, keep going

        try:
            job = parse_job_detail(detail_html, link)
            jobs.append(job)
        except Exception as error:  # never let one bad page kill the run
            log.warning("Could not parse %s (%s)", link, error)

        time.sleep(DELAY_BETWEEN_REQUESTS)  # be polite

    log.info("Successfully scraped %d jobs", len(jobs))

    if not jobs:
        log.error("No jobs were scraped, nothing to save.")
        return

    # Step 4: save the results.
    save_to_csv(jobs, CSV_PATH)
    save_to_sqlite(jobs, DB_PATH)
    log.info("Done! Open %s to see the results.", CSV_PATH)


if __name__ == "__main__":
    main()
