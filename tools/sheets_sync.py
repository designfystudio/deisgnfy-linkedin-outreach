"""
Push new leads directly to Google Sheets via gspread + service account.
Appends rows to a persistent sheet; never overwrites existing data.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import GOOGLE_CREDENTIALS_PATH, GOOGLE_SHARE_EMAIL, GOOGLE_SHEET_NAME, TMP_DIR
from tools.db import get_unsynced_leads, mark_leads_synced, get_all_leads
from tools.export_csv import flatten_score_breakdown, COLUMNS

SCOPES = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive",
]


def get_client():
    if not GOOGLE_CREDENTIALS_PATH or not os.path.exists(GOOGLE_CREDENTIALS_PATH):
        raise EnvironmentError(
            f"Google credentials not found at '{GOOGLE_CREDENTIALS_PATH}'. "
            "See CLAUDE.md 'Google Sheets Setup' for instructions."
        )
    import gspread
    from google.oauth2.service_account import Credentials
    creds = Credentials.from_service_account_file(GOOGLE_CREDENTIALS_PATH, scopes=SCOPES)
    return gspread.authorize(creds)


def _lead_to_row(lead: dict) -> list:
    flat = flatten_score_breakdown(lead)
    merged = {**lead, **flat}
    return [str(merged.get(col, "") or "") for col, _ in COLUMNS]


def push_new_leads() -> tuple[str, int]:
    """Append unsynced leads to the Google Sheet. Returns (sheet_url, count)."""
    import gspread

    leads = get_unsynced_leads()
    client = get_client()

    try:
        sh = client.open(GOOGLE_SHEET_NAME)
        if leads:
            ws = sh.sheet1
            rows = [_lead_to_row(l) for l in leads]
            ws.append_rows(rows, value_input_option="RAW")
    except gspread.SpreadsheetNotFound:
        raise EnvironmentError(
            f"Sheet '{GOOGLE_SHEET_NAME}' not found.\n\n"
            "One-time setup:\n"
            "  1. Go to sheets.google.com and create a blank sheet\n"
            f"  2. Name it exactly: {GOOGLE_SHEET_NAME}\n"
            "  3. Click Share → add this email as Editor:\n"
            "     cc-01-786@future-shuttle-496904-f3.iam.gserviceaccount.com\n"
            "  4. Run python main.py sync again"
        )

    os.makedirs(TMP_DIR, exist_ok=True)
    with open(os.path.join(TMP_DIR, "sheet_id.txt"), "w") as f:
        f.write(sh.url)

    if leads:
        mark_leads_synced([l["linkedin_url"] for l in leads])

    return sh.url, len(leads)


def _sheet_not_found_error() -> EnvironmentError:
    return EnvironmentError(
        f"Sheet '{GOOGLE_SHEET_NAME}' not found.\n\n"
        "One-time setup:\n"
        "  1. Go to sheets.google.com and create a blank sheet\n"
        f"  2. Name it exactly: {GOOGLE_SHEET_NAME}\n"
        "  3. Click Share -> add this email as Editor:\n"
        "     cc-01-786@future-shuttle-496904-f3.iam.gserviceaccount.com\n"
        "  4. Run python main.py sync again"
    )


def rebuild_sheet() -> tuple[str, int]:
    """Wipe the worksheet and rewrite it from the current DB, EXCLUDING skipped
    leads. Use this to purge stale rows synced before the disqualification rules
    existed (the normal sync only appends and can't remove old garbage)."""
    import gspread

    client = get_client()
    try:
        sh = client.open(GOOGLE_SHEET_NAME)
    except gspread.SpreadsheetNotFound:
        raise _sheet_not_found_error()

    ws = sh.sheet1
    ws.clear()

    header = [label for _, label in COLUMNS]
    leads = [l for l in get_all_leads() if (l.get("status") or "") != "skipped"]
    rows = [header] + [_lead_to_row(l) for l in leads]
    ws.append_rows(rows, value_input_option="RAW")

    if leads:
        mark_leads_synced([l["linkedin_url"] for l in leads])

    os.makedirs(TMP_DIR, exist_ok=True)
    with open(os.path.join(TMP_DIR, "sheet_id.txt"), "w") as f:
        f.write(sh.url)

    return sh.url, len(leads)
