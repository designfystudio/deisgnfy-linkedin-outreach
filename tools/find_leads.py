"""
Find LinkedIn profile URLs via DuckDuckGo (free, no API key needed).
Parses name, title, company from search result snippets immediately.
Deduplicates against existing DB entries.
"""
import re
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import SEARCH_QUERIES, DAILY_LEAD_LIMIT
from tools.db import init_db, url_exists, insert_lead

LINKEDIN_PROFILE_RE = re.compile(
    r"https?://(?:[\w-]+\.)?linkedin\.com/in/[a-zA-Z0-9\-_%]+/?",
    re.IGNORECASE,
)


def _clean_url(url: str) -> str:
    url = url.rstrip("/").split("?")[0].lower()
    url = re.sub(r"^https?://[\w-]+\.linkedin\.com/in/", "https://www.linkedin.com/in/", url)
    return url


def _ddg_search(query: str, max_results: int = 15) -> list[dict]:
    from ddgs import DDGS
    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append(r)
    except Exception as e:
        print(f"  DDG search error: {e}")
    return results


def _is_linkedin_profile(url: str) -> bool:
    return bool(LINKEDIN_PROFILE_RE.match(url or ""))


def find_leads(limit: int = None) -> list[str]:
    init_db()
    cap = limit or DAILY_LEAD_LIMIT

    # Spread the cap ACROSS queries instead of draining it on the first few.
    # SEARCH_QUERIES is interleaved by vertical (Tech, SMB, Ecom, ...), so
    # taking a small quota per query guarantees every vertical is represented.
    # The old code took unlimited leads per query and broke at the cap, so the
    # leading Tech/SaaS queries filled it and SMB/Ecom never ran.
    per_query = max(1, cap // len(SEARCH_QUERIES))
    found = []

    for i, query in enumerate(SEARCH_QUERIES):
        if len(found) >= cap:
            break
        # Polite delay between queries to avoid rate limiting
        if i > 0:
            time.sleep(2)

        results = _ddg_search(query, max_results=15)
        taken = 0
        for r in results:
            if taken >= per_query or len(found) >= cap:
                break
            url = r.get("href", "")
            if not _is_linkedin_profile(url):
                continue
            url = _clean_url(url)
            if url_exists(url):
                continue

            raw_title = r.get("title", "")
            raw_snippet = r.get("body", "")
            insert_lead(url, raw_title=raw_title, raw_snippet=raw_snippet)
            found.append(url)
            taken += 1

    return found


if __name__ == "__main__":
    urls = find_leads()
    for url in urls:
        print(url)
    print(f"\n{len(urls)} new leads found.")
