"""
Scrape a company website with requests + BeautifulSoup (free).
Use Gemini to rate the brand quality 1-5.
"""
import sys
import os
import json
import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import GROQ_API_KEY, REQUEST_HEADERS
from tools.db import get_leads, update_lead


def scrape_homepage(url: str) -> str | None:
    if not url:
        return None
    if not url.startswith("http"):
        url = "https://" + url
    try:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=12, allow_redirects=True)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "html.parser")

        # Remove noise
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()

        title = soup.title.string.strip() if soup.title else ""
        meta_desc = ""
        meta = soup.find("meta", attrs={"name": "description"})
        if meta:
            meta_desc = meta.get("content", "")

        h1s = " | ".join(h.get_text(strip=True) for h in soup.find_all("h1")[:3])
        body_text = soup.get_text(separator=" ", strip=True)[:1500]

        return f"Title: {title}\nMeta: {meta_desc}\nH1s: {h1s}\nContent: {body_text}"
    except Exception:
        return None


def score_brand_with_ai(content: str, company: str) -> tuple[int, str]:
    from tools.groq_client import call_groq

    prompt = (
        f"Company: {company}\n\n"
        f"Homepage content:\n{content}\n\n"
        "You are a brand strategist assessing whether this company needs professional branding help. "
        "Rate their brand: 1 (very weak/generic/no clear identity), 2 (below average), "
        "3 (adequate but unremarkable), 4 (good, professional), 5 (excellent, distinctive). "
        'Respond with ONLY valid JSON, no markdown: {"score": N, "note": "one sentence reason"}. '
        "If content is sparse, return score 1 and explain."
    )
    raw = call_groq(prompt).strip().strip("`").strip()
    if raw.startswith("json"):
        raw = raw[4:].strip()
    try:
        result = json.loads(raw)
        return int(result["score"]), str(result["note"])
    except Exception:
        return 1, "Could not parse brand assessment."


def score_brand(url: str, company: str) -> tuple[int, str]:
    if not url:
        return 1, "No company website found — likely needs brand identity work."
    content = scrape_homepage(url)
    if not content or len(content) < 80:
        return 1, "Website unreachable or content too sparse to assess."
    if not GROQ_API_KEY:
        return 2, "Brand not AI-scored (GROQ_API_KEY not set)."
    return score_brand_with_ai(content, company)


def scrape_brands_for_leads(limit: int = None) -> int:
    leads = get_leads(enriched=True)
    if limit:
        leads = leads[:limit]

    count = 0
    for lead in leads:
        if lead.get("brand_score"):
            continue
        url = lead.get("company_website", "")
        company = lead.get("company", "")
        brand_score, brand_note = score_brand(url, company)
        update_lead(lead["linkedin_url"], brand_score=brand_score, brand_note=brand_note)
        count += 1
    return count


if __name__ == "__main__":
    n = scrape_brands_for_leads()
    print(f"{n} brands scored.")
