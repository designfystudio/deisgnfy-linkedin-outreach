"""
Score enriched leads 0-100 based on Designfy Studio's ideal client signals.
"""
import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import SCORE_WEIGHTS, TARGET_INDUSTRIES, REBRAND_KEYWORDS
from tools.db import get_leads, update_lead

CURRENT_YEAR = datetime.utcnow().year


def _recently_founded(lead: dict) -> tuple[int, str]:
    year = lead.get("founded_year")
    if not year:
        return 0, "founded year unknown"
    age = CURRENT_YEAR - int(year)
    if age <= 2:
        return SCORE_WEIGHTS["recently_founded"], f"founded {year} ({age}yr old)"
    return 0, f"founded {year} ({age}yr old)"


def _actively_hiring(lead: dict) -> tuple[int, str]:
    size = lead.get("company_size", "") or ""
    # Proxycurl sometimes returns growth signals; infer from size ranges
    # A company with 1-10 employees that was recently founded is likely hiring
    small_but_growing = any(s in size for s in ["1-10", "11-50", "2-10"])
    if small_but_growing and lead.get("founded_year"):
        age = CURRENT_YEAR - int(lead["founded_year"])
        if age <= 3:
            return SCORE_WEIGHTS["actively_hiring"], "small & growing company"
    return 0, "no clear hiring signal"


def _weak_brand(lead: dict) -> tuple[int, str]:
    brand_score = lead.get("brand_score")
    if brand_score is None:
        return SCORE_WEIGHTS["weak_brand"] // 2, "brand not assessed (no website)"
    if int(brand_score) <= 2:
        note = lead.get("brand_note", "weak brand detected")
        return SCORE_WEIGHTS["weak_brand"], note
    return 0, "brand appears adequate or strong"


def _rebrand_signal(lead: dict) -> tuple[int, str]:
    post = (lead.get("recent_post_snippet", "") or "").lower()
    headline = (lead.get("headline", "") or "").lower()
    combined = post + " " + headline
    matched = [kw for kw in REBRAND_KEYWORDS if kw in combined]
    if matched:
        return SCORE_WEIGHTS["rebrand_signal"], f"signal: '{matched[0]}'"
    return 0, "no launch/rebrand signal"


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
        ("recently_founded", _recently_founded(lead)),
        ("actively_hiring", _actively_hiring(lead)),
        ("weak_brand", _weak_brand(lead)),
        ("rebrand_signal", _rebrand_signal(lead)),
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
