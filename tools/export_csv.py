"""
Export all leads from SQLite to a structured CSV file.
Claude Code then uses Google Drive MCP to push this CSV to Google Sheets.
"""
import sys
import os
import csv
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import EXPORT_PATH, TMP_DIR
from tools.db import get_all_leads

COLUMNS = [
    # Lead Info
    ("linkedin_url", "LinkedIn URL"),
    ("full_name", "Name"),
    ("title", "Title"),
    ("company", "Company"),
    ("company_website", "Website"),
    ("industry", "Industry"),
    ("company_size", "Company Size"),
    ("founded_year", "Founded Year"),
    ("location", "Location"),
    ("headline", "Headline"),
    ("follower_count", "Followers"),
    ("recent_post_snippet", "Recent Post"),
    # Scoring
    ("score", "Score (0-100)"),
    ("brand_score", "Brand Score (1-5)"),
    ("brand_note", "Brand Note"),
    # Score breakdown (flattened)
    ("score_early_stage", "Score: Early Stage"),
    ("score_founder_role", "Score: Founder/Owner Role"),
    ("score_weak_brand", "Score: Weak Brand"),
    ("score_small_scale", "Score: Small Scale"),
    ("score_industry_match", "Score: Industry Match"),
    ("disqualified", "Disqualified Reason"),
    # Outreach
    ("connection_message", "Connection Note"),
    ("dm_message", "Follow-up DM"),
    # Status
    ("status", "Status"),
    ("created_at", "Added On"),
    ("updated_at", "Last Updated"),
]


def flatten_score_breakdown(lead: dict) -> dict:
    raw = lead.get("score_breakdown") or "{}"
    try:
        breakdown = json.loads(raw)
    except Exception:
        breakdown = {}
    return {
        "score_early_stage": breakdown.get("early_stage_signal", {}).get("points", ""),
        "score_founder_role": breakdown.get("founder_owner_role", {}).get("points", ""),
        "score_weak_brand": breakdown.get("weak_brand", {}).get("points", ""),
        "score_small_scale": breakdown.get("small_scale_signal", {}).get("points", ""),
        "score_industry_match": breakdown.get("industry_match", {}).get("points", ""),
        "disqualified": breakdown.get("disqualified", ""),
    }


def export_csv() -> str:
    os.makedirs(TMP_DIR, exist_ok=True)
    leads = get_all_leads()

    with open(EXPORT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[col for col, _ in COLUMNS])
        writer.writerow({col: label for col, label in COLUMNS})

        for lead in leads:
            flat = flatten_score_breakdown(lead)
            lead.update(flat)
            row = {col: lead.get(col, "") for col, _ in COLUMNS}
            writer.writerow(row)

    return EXPORT_PATH


if __name__ == "__main__":
    path = export_csv()
    print(f"Exported to: {path}")
