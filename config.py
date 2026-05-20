import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DAILY_LEAD_LIMIT = int(os.getenv("DAILY_LEAD_LIMIT", "20"))
GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json")
GOOGLE_SHARE_EMAIL = os.getenv("GOOGLE_SHARE_EMAIL", "")
GOOGLE_SHEET_NAME = "Designfy Studio — LinkedIn Leads"

DB_PATH = os.path.join(os.path.dirname(__file__), "leads.db")
TMP_DIR = os.path.join(os.path.dirname(__file__), ".tmp")
EXPORT_PATH = os.path.join(TMP_DIR, "leads_export.csv")

GROQ_MODEL = "llama-3.3-70b-versatile"

# Lead scoring weights (must sum to 100)
SCORE_WEIGHTS = {
    "recently_founded": 25,   # Company founded < 2 years ago
    "actively_hiring": 20,    # Hiring signals in snippet/headline
    "weak_brand": 20,         # Brand score <= 2 from website analysis
    "rebrand_signal": 20,     # Recent post about launch, rebrand, pivot
    "industry_match": 15,     # In one of our three target industries
}

TARGET_INDUSTRIES = [
    "saas", "software", "technology", "tech startup", "b2b software",
    "ecommerce", "e-commerce", "dtc", "direct to consumer", "shopify", "retail",
    "food", "beverage", "wellness", "lifestyle", "consumer goods", "cpg",
    "health", "beauty", "fashion", "apparel",
]

REBRAND_KEYWORDS = [
    "launching", "just launched", "rebrand", "rebranding", "new brand",
    "new identity", "brand refresh", "pivot", "new chapter", "excited to announce",
    "thrilled to share", "officially launched", "going live",
]

# DuckDuckGo search query templates for finding LinkedIn founder/owner profiles
SEARCH_QUERIES = [
    'site:linkedin.com/in "founder" OR "co-founder" "saas" OR "software" OR "startup" -recruiter -hiring',
    'site:linkedin.com/in "founder" OR "owner" OR "brand owner" "ecommerce" OR "DTC" OR "shopify" -recruiter',
    'site:linkedin.com/in "founder" OR "owner" OR "brand owner" "food" OR "wellness" OR "lifestyle" OR "CPG" -recruiter',
    'site:linkedin.com/in "small business owner" OR "SMB owner" OR "shop owner" -recruiter -hiring',
]

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
