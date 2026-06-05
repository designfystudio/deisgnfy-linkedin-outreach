"""
Score enriched leads 0-100 based on Designfy Studio's ideal client signals.

ICP: small-to-medium business owners + seed/pre-seed startup founders.

All signals are read from the DuckDuckGo snippet text (raw_title + raw_snippet
+ headline) that we already store at find time. LinkedIn /in/ snippets do NOT
contain a founded-year or an employee-count, so we score on STAGE LANGUAGE
instead of regex-extracted structured fields. Big/famous founders are removed
up front by _disqualify().
"""
import re
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import (
    clean_primary as _primary,
    SCORE_WEIGHTS,
    TARGET_INDUSTRIES,
    EARLY_STAGE_KEYWORDS,
    SMALL_REVENUE_RE_SRC,
    FOUNDER_ROLE_KEYWORDS,
    DISQUALIFY_SIGNALS,
    SCALE_MONEY_RE_SRC,
    NON_FOUNDER_SIGNALS,
    SERVICE_PROVIDER_SIGNALS,
    BOILERPLATE_SIGNALS,
    UNICORN_DENYLIST,
)
from tools.db import get_leads, update_lead

SMALL_REVENUE_RE = re.compile(SMALL_REVENUE_RE_SRC, re.IGNORECASE)
SCALE_MONEY_RE = re.compile(SCALE_MONEY_RE_SRC, re.IGNORECASE)
CONNECTIONS_RE = re.compile(r"([\d,]+)\s*connections", re.IGNORECASE)

# _primary (imported from config as clean_primary) strips DuckDuckGo result
# contamination — text bleeding in from other results after an ellipsis.

# A denylisted name followed by a platform-usage word ("Shopify store",
# "Shopify expert", "Shopify agency") means the person USES the platform — it
# is not their employer. Guard the denylist match against these.
_PLATFORM_SUFFIX = (
    r"(?!\s+(?:store|stores|plus|expert|experts|agency|agencies|brand|brands|dev|"
    r"developer|developers|seo|partner|partners|consultant|setup|website|theme|"
    r"merchant|seller|sellers|app|apps|ads|"
    # LinkedIn-as-a-platform phrases (vs LinkedIn-the-employer)
    r"top|voice|influencer|learning|premium|creator|news|live|post|profile))"
)


def _lead_text(lead: dict) -> str:
    """All snippet-derived text for one lead, lowercased and de-contaminated."""
    parts = [
        _primary(lead.get("raw_title", "")),
        _primary(lead.get("raw_snippet", "")),
        _primary(lead.get("headline", "")),
        _primary(lead.get("title", "")),
        lead.get("company", ""),
    ]
    return " ".join(p or "" for p in parts).lower()


def _parsed_connections(lead: dict) -> int | None:
    """Return the connection count if the snippet shows an explicit number.

    '181 connections' -> 181. '500+ connections' -> 500 (LinkedIn caps the
    display at 500+, so it's only a neutral signal, never a strong one).
    """
    text = (lead.get("raw_snippet", "") or "") + " " + (lead.get("headline", "") or "")
    m = CONNECTIONS_RE.search(text)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _disqualify(lead: dict) -> tuple[bool, str]:
    """Return (True, reason) if the lead is outside the ICP (too big / not a
    prospect). Disqualified leads are dropped to score 0 / status 'skipped'."""
    text = _lead_text(lead)
    title = (_primary(lead.get("raw_title", "")) + " " + _primary(lead.get("title", ""))).lower()
    role_in_title = any(k in title for k in FOUNDER_ROLE_KEYWORDS)

    # Pure LinkedIn chrome — no real data to act on. But keep it if the TITLE
    # still names a founder/owner role (the snippet just failed to extract).
    if not role_in_title:
        for kw in BOILERPLATE_SIGNALS:
            if kw in text:
                return True, f"boilerplate-only snippet: '{kw}'"

    # Known unicorns / public companies. Match ONLY when the name is the
    # person's EMPLOYER in the title ("CEO, Shopify" / "at Shopify" / "@ X"),
    # never a passing mention or platform usage ("Shopify store") — every DTC
    # founder writes "Shopify" in their bio.
    # Employer markers exclude "|" on purpose: every LinkedIn title ends in
    # "| LinkedIn", which would otherwise match the 'linkedin' denylist entry.
    for name in UNICORN_DENYLIST:
        if re.search(rf"(?:\bat\b|@|,|\bof\b)\s*{re.escape(name)}\b{_PLATFORM_SUFFIX}", title):
            return True, f"works at large company: '{name}'"

    # Funding stage / public / acquisition / big-team / long-tenure scale.
    for kw in DISQUALIFY_SIGNALS:
        if kw in text:
            return True, f"scale signal: '{kw}'"

    # Big money in a revenue/funding context ($100M, raised $250m, 100M+ ARR…).
    mm = SCALE_MONEY_RE.search(text)
    if mm:
        return True, f"scale money signal: '{mm.group(0).strip()}'"

    # Investors / advisors / VCs are not clients.
    for kw in NON_FOUNDER_SIGNALS:
        if kw in text:
            return True, f"non-founder role: '{kw.strip()}'"

    # Agencies selling growth/SEO services to other brands = competitors.
    for kw in SERVICE_PROVIDER_SIGNALS:
        if kw in text:
            return True, f"service-provider signal: '{kw}'"

    return False, ""


def _early_stage_signal(lead: dict) -> tuple[int, str]:
    text = _lead_text(lead)
    matched = [kw for kw in EARLY_STAGE_KEYWORDS if kw in text]
    if matched:
        return SCORE_WEIGHTS["early_stage_signal"], f"early-stage: '{matched[0]}'"
    if SMALL_REVENUE_RE.search(text):
        return SCORE_WEIGHTS["early_stage_signal"], "small revenue/MRR signal ($k)"
    return 0, "no early-stage signal"


def _founder_owner_role(lead: dict) -> tuple[int, str]:
    text = (lead.get("title", "") or "") + " " + (lead.get("raw_title", "") or "")
    text = text.lower()
    matched = [kw for kw in FOUNDER_ROLE_KEYWORDS if kw in text]
    if matched:
        return SCORE_WEIGHTS["founder_owner_role"], f"role: '{matched[0]}'"
    return 0, "no clear founder/owner role"


def _weak_brand(lead: dict) -> tuple[int, str]:
    """Only reward a weak brand when a website was ACTUALLY assessed and scored
    low. The 'no website found' default (brand_score=1) no longer earns points —
    it was rewarding enrichment failure, which famous founders trip constantly."""
    brand_score = lead.get("brand_score")
    note = (lead.get("brand_note", "") or "").lower()
    if brand_score is None:
        return 0, "brand not assessed"
    # scrape_brand returns score 1 with this note when no site was found/reachable.
    if "no company website found" in note or "unreachable" in note:
        return 0, "no website assessed (not scored)"
    if int(brand_score) <= 2:
        return SCORE_WEIGHTS["weak_brand"], lead.get("brand_note", "weak brand detected")
    return 0, "brand appears adequate or strong"


def _small_scale_signal(lead: dict) -> tuple[int, str]:
    """Reward genuinely small operators: low connection count and no scale
    language. A sub-1000 explicit connection count is a strong small signal."""
    conns = _parsed_connections(lead)
    if conns is not None and conns < 1000:
        return SCORE_WEIGHTS["small_scale_signal"], f"{conns} connections (small network)"
    text = _lead_text(lead)
    if any(s in text for s in ["1-10 employees", "2-10 employees", "solo", "just me", "team of"]):
        return SCORE_WEIGHTS["small_scale_signal"], "small-team signal"
    return 0, "no small-scale signal"


def _industry_match(lead: dict) -> tuple[int, str]:
    industry = (lead.get("industry", "") or "").lower()
    headline = (lead.get("headline", "") or "").lower()
    combined = industry + " " + headline
    for target in TARGET_INDUSTRIES:
        if target in combined:
            return SCORE_WEIGHTS["industry_match"], f"industry: {industry or target}"
    return 0, f"industry not matched ({industry})"


def score_lead(lead: dict) -> tuple[int, dict]:
    checks = [
        ("early_stage_signal", _early_stage_signal(lead)),
        ("founder_owner_role", _founder_owner_role(lead)),
        ("weak_brand", _weak_brand(lead)),
        ("small_scale_signal", _small_scale_signal(lead)),
        ("industry_match", _industry_match(lead)),
    ]
    total = 0
    breakdown = {}
    for key, (pts, reason) in checks:
        total += pts
        breakdown[key] = {"points": pts, "max": SCORE_WEIGHTS[key], "reason": reason}
    return min(total, 100), breakdown


def score_all_leads() -> int:
    leads = get_leads(enriched=True, scored=False)
    count = 0
    for lead in leads:
        disqualified, reason = _disqualify(lead)
        if disqualified:
            update_lead(
                lead["linkedin_url"],
                score=0,
                score_breakdown=json.dumps({"disqualified": reason}),
                scored=1,
                status="skipped",
            )
            count += 1
            continue

        score, breakdown = score_lead(lead)
        update_lead(
            lead["linkedin_url"],
            score=score,
            score_breakdown=json.dumps(breakdown),
            scored=1,
        )
        count += 1
    return count


if __name__ == "__main__":
    n = score_all_leads()
    print(f"{n} leads scored.")
