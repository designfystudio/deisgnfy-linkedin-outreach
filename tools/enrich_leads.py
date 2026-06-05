"""
Enrich leads by parsing their DuckDuckGo search snippet data (free, no API).
Also attempts to find the company website via a DDG search.
"""
import re
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import clean_primary
from tools.db import get_leads, update_lead

# LinkedIn page title patterns:
# "John Smith - Founder & CEO at TechCorp | LinkedIn"
# "Jane Doe - Co-Founder | LinkedIn"
TITLE_RE = re.compile(
    r"^(?P<name>[^|–\-]+?)\s*[-–]\s*(?P<role>.+?)\s*(?:\|\s*LinkedIn|$)",
    re.IGNORECASE,
)
AT_COMPANY_RE = re.compile(r"\bat\s+(?P<company>.+?)(?:\s*[|·,]|$)", re.IGNORECASE)

# LinkedIn snippet patterns:
# "Founder at TechCorp · San Francisco · 3K followers"
SNIPPET_LOCATION_RE = re.compile(r"·\s*([^·|]+(?:Area|City|York|London|Angeles|Francisco|[A-Z][a-z]+ [A-Z][a-z]+))")
FOLLOWERS_RE = re.compile(r"([\d,.]+[KkMm]?)\s*followers", re.IGNORECASE)
# LinkedIn /in/ snippets rarely show "followers" but very often show
# "181 connections" / "500+ connections" — a useful network-size proxy.
CONNECTIONS_RE = re.compile(r"([\d,]+)\s*connections", re.IGNORECASE)
FOUNDED_RE = re.compile(r"(?:founded|est\.?|established)\s*(?:in\s*)?(\d{4})", re.IGNORECASE)

SIZE_RANGE_RE = re.compile(
    r"\b(1[-–]10|2[-–]10|11[-–]50|51[-–]200|201[-–]500|501[-–]1[,.]?000|1[,.]?001[-–]5[,.]?000|5[,.]?001\+?|10[,.]?001\+?)\s*employees?\b",
    re.IGNORECASE,
)


def _parse_name_and_role(raw_title: str) -> tuple[str, str, str]:
    """Returns (full_name, title, company)."""
    m = TITLE_RE.match(raw_title or "")
    if not m:
        return "", "", ""
    name = m.group("name").strip()
    role_part = m.group("role").strip()

    company = ""
    at_m = AT_COMPANY_RE.search(role_part)
    if at_m:
        company = at_m.group("company").strip().rstrip("|").strip()
        title = role_part[: at_m.start()].strip().rstrip("at").strip()
    else:
        title = role_part
    return name, title, company


def _parse_location(snippet: str) -> str:
    m = SNIPPET_LOCATION_RE.search(snippet or "")
    return m.group(1).strip() if m else ""


def _parse_followers(snippet: str) -> int:
    m = FOLLOWERS_RE.search(snippet or "")
    if not m:
        return 0
    val = m.group(1).replace(",", "").upper()
    if "K" in val:
        return int(float(val.replace("K", "")) * 1000)
    if "M" in val:
        return int(float(val.replace("M", "")) * 1_000_000)
    try:
        return int(val)
    except ValueError:
        return 0


def _parse_network_size(snippet: str) -> int:
    """Followers if present, else connection count ('181 connections',
    '500+ connections'). Used downstream as a small-network proxy."""
    followers = _parse_followers(snippet)
    if followers:
        return followers
    m = CONNECTIONS_RE.search(snippet or "")
    if not m:
        return 0
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return 0


def _infer_industry(name: str, title: str, company: str, snippet: str) -> str:
    combined = f"{title} {company} {snippet}".lower()
    checks = [
        (["saas", "software", "b2b", "api", "platform", "app", "tech", "ai", "ml"], "SaaS / Tech"),
        (["ecommerce", "e-commerce", "shopify", "dtc", "direct to consumer", "retail", "store"], "E-commerce / DTC"),
        (["food", "beverage", "cpg", "consumer goods", "fmcg", "grocery", "drink"], "Food / CPG"),
        (["wellness", "health", "fitness", "beauty", "skincare", "lifestyle"], "Lifestyle / Wellness"),
        (["fashion", "apparel", "clothing", "accessories"], "Fashion / Apparel"),
    ]
    for keywords, label in checks:
        if any(kw in combined for kw in keywords):
            return label
    return ""


def _find_company_website(company: str) -> str:
    """Search DDG for the company's official website."""
    if not company or len(company) < 2:
        return ""
    from ddgs import DDGS
    query = f'"{company}" official website'
    skip_domains = {"linkedin.com", "facebook.com", "twitter.com", "instagram.com",
                    "youtube.com", "crunchbase.com", "glassdoor.com", "wikipedia.org"}
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=5):
                url = r.get("href", "")
                domain = re.sub(r"https?://(?:www\.)?", "", url).split("/")[0].lower()
                if not any(skip in domain for skip in skip_domains):
                    return url.split("?")[0]
    except Exception:
        pass
    return ""


def enrich_leads(limit: int = None) -> int:
    unenriched = get_leads(enriched=False)
    if limit:
        unenriched = unenriched[:limit]

    count = 0
    for i, lead in enumerate(unenriched):
        if i > 0:
            time.sleep(1)  # polite delay for website lookup

        # Strip DDG contamination (other results bleeding in after an ellipsis)
        # so parsed name/title/company/headline are clean for scoring + outreach.
        raw_title = clean_primary(lead.get("raw_title", "") or "")
        raw_snippet = clean_primary(lead.get("raw_snippet", "") or "")

        name, title, company = _parse_name_and_role(raw_title)
        location = _parse_location(raw_snippet)
        followers = _parse_network_size(raw_snippet)
        industry = _infer_industry(name, title, company, raw_snippet)
        founded_year = None
        m = FOUNDED_RE.search(raw_snippet)
        if m:
            founded_year = int(m.group(1))

        size_m = SIZE_RANGE_RE.search(raw_snippet)
        company_size = size_m.group(1) if size_m else ""

        # Try to find company website
        website = ""
        if company:
            website = _find_company_website(company)

        update_lead(
            lead["linkedin_url"],
            full_name=name,
            title=title,
            company=company,
            company_website=website,
            industry=industry,
            company_size=company_size,
            location=location,
            headline=raw_snippet[:255],
            follower_count=followers,
            founded_year=founded_year,
            enriched=1,
        )
        count += 1

    return count


if __name__ == "__main__":
    n = enrich_leads()
    print(f"{n} leads enriched.")
