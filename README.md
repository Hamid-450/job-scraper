# Job Scraper 🕸️

A small, beginner-friendly **web scraper** written in Python. It collects job
postings from [`realpython.github.io/fake-jobs`](https://realpython.github.io/fake-jobs/)
— a website built specifically for practicing web scraping — and saves the
results as a **CSV file** and a **SQLite database**.

This project was written as a portfolio example of a clean, reliable
data-extraction pipeline.

---

## What it does

1. Downloads the main page listing ~100 job postings.
2. For each job, follows the link to that job's **own detail page**
   (one request per job — this is called *two-level scraping*).
3. Extracts clean, structured data for every job:
   `title`, `company`, `location`, `date`, `description`, `url`.
4. Saves everything to both `output/jobs.csv` and `output/jobs.db`.

---

## Tools used

| Tool | Why |
|------|-----|
| **Requests** | Downloading the web pages over HTTP |
| **BeautifulSoup** | Parsing HTML and selecting elements with CSS selectors |
| **csv** (built-in) | Writing the results to a spreadsheet-friendly file |
| **sqlite3** (built-in) | Storing the results in a small SQL database |

---

## How to run

```bash
# 1. (Optional but recommended) create a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 2. Install the dependencies
pip install -r requirements.txt

# 3. Run the scraper
python scraper.py
```

After it finishes you will find:

- `output/jobs.csv` — open it in Excel or Google Sheets
- `output/jobs.db` — a SQLite database you can query with any SQL tool

### Peeking at the database

```bash
sqlite3 output/jobs.db "SELECT title, company, location FROM jobs LIMIT 5;"
```

---

## How reliability and data quality are handled

Web pages break, servers time out, and layouts change. This scraper is built
to keep going and to produce clean data:

- **Custom User-Agent + timeout** on every request.
- **Automatic retries** (up to 3 attempts) when a request fails.
- **Polite delay** between requests so the server is not overloaded.
- **Isolated error handling** — one broken page is skipped, the run continues.
- **Data cleaning** — whitespace is stripped and empty fields become `"N/A"`.
- **Deduplication** — the same job is never saved twice
  (the database also enforces a `UNIQUE` constraint on the URL).
- **Progress logging** so you can always see what is happening.

---

## Responsible scraping

This project targets a website that is **made and licensed for scraping
practice**, so it does not violate any terms of service. When scraping real
websites you should always check the site's `robots.txt` and terms of use,
scrape slowly, and only collect public data.

---

## Project structure

```
job-scraper/
├── scraper.py         # all the scraping logic, with comments
├── requirements.txt   # external dependencies
├── README.md          # this file
├── .gitignore
└── output/            # jobs.csv + jobs.db (created when you run the script)
```

---

## Possible next steps

Ideas for extending the project:

- Add command-line options (e.g. filter by keyword or location).
- Export to Excel (`.xlsx`) with **pandas**.
- Handle real *next-page* pagination on a multi-page site.
- Schedule the scraper to run automatically and track new postings over time.
