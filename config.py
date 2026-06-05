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
#
# IMPORTANT LEARNING: LinkedIn /in/ DuckDuckGo snippets do NOT contain a
# founded-year ("founded 2021") or an employee-count ("11-50 employees").
# The old weights leaned 45% on exactly those two fields, so they always
# scored 0 and the famous-founder profiles slipped through. We now score on
# the STAGE LANGUAGE that actually appears in the snippet text instead.
SCORE_WEIGHTS = {
    "early_stage_signal": 30,   # seed/pre-seed/stealth/building/bootstrapped language
    "founder_owner_role": 20,   # genuinely a founder/owner of an operating company
    "weak_brand": 20,           # website actually scraped AND scored <= 2
    "small_scale_signal": 15,   # low connections / no scale language / 1-10 employees
    "industry_match": 15,       # in one of our three target industries
}

# --- Positive ICP signals: seed/pre-seed founders & small-business owners ---
EARLY_STAGE_KEYWORDS = [
    "pre-seed", "preseed", "pre seed", "seed stage", "seed round", "seed-stage",
    "stealth", "stealth mode", "building", "early-stage", "early stage",
    "bootstrapped", "bootstrapping", "self-funded", "indie", "indie hacker",
    "solo founder", "solopreneur", "first customers", "first paying", "mvp",
    "just launched", "recently launched", "pre-launch", "pre launch",
    "0 to 1", "0-1", "day one", "side project", "building in public",
]

# Small-MRR / small-revenue language is a positive (early) signal. We only
# match the "$Nk" form here; "$Nm"/"$NM"/"million" lives in the scale signals.
SMALL_REVENUE_RE_SRC = r"\$\s?\d{1,3}\s?k\b"  # e.g. $15k, $150k MRR

# --- Founder / owner role detection (must be a real operator, not staff) ---
FOUNDER_ROLE_KEYWORDS = [
    "founder", "co-founder", "cofounder", "owner", "co-owner",
    "founding", "ceo & founder", "founder & ceo", "founder/ceo",
]

# --- Hard-disqualify signals (lead -> score 0, status 'skipped') ---

# Funding stage / public-company / acquisition scale (Series A and above is out).
DISQUALIFY_SIGNALS = [
    "series a", "series b", "series c", "series d", "series e",
    "ipo", "public company", "publicly traded", "publicly-traded",
    "nasdaq", "nyse", "went public",
    "acquired by", "acquisition by", "1x exit", "2x exit", "3x exit",
    "successful exit", "unicorn", "$1b", "$1 b", "decacorn",
    "7-10 figure", "7 to 10 figure", "7 figure", "8 figure", "9 figure",
    "$100m", "100m+", "$100 m", "$50m", "$500m",
    "250+ team", "250+ engineers", "500+ employees", "1000+ employees",
    "1,000+ employees", "10,000+", "5,000 customers", "5000 customers",
    "20+ years", "25+ years", "30+ years", "fortune 500", "fortune500",
]

# Revenue/funding "$Nm"/"million"/"billion" only disqualifies in a money
# context — guarded by regex so LinkedIn's "1 billion members" chrome and a
# tiny "$15k" never trip it.
SCALE_MONEY_RE_SRC = r"(?:\$\s?\d{2,4}\s?m(?:m|illion)?\b|\$\s?\d+(?:\.\d+)?\s?b(?:illion)?\b|\d{2,4}m\+\s*(?:revenue|arr)|raised\s+\$\s?\d{2,4})"

# Non-founder roles: investors / advisors / mentors are NOT clients.
# NOTE: 'coach', 'consultant', 'agency', 'studio' are intentionally NOT here —
# the SMB vertical TARGETS coaches/consultants and creative-agency/design-studio
# owners as clients.
NON_FOUNDER_SIGNALS = [
    "investor", "angel investor", "angel inves", "venture capital",
    "venture partner", "general partner", " vc ", "vc fund", "vc firm",
    "ventures", ".vc", "investing in", "i invest", "we invest", "our portfolio",
    "strategic advisor", "board member", "board of directors", "limited partner",
    "fund manager", "managing partner", "keynote speaker",
]

# Service providers selling growth/SEO/marketing to other brands = competitors,
# not prospects. Heuristic phrases that signal "I sell services to brands".
SERVICE_PROVIDER_SIGNALS = [
    "i help", "we help", "helping brands", "helping founders", "helping companies",
    "results delivered", "brands scaled", "revenue generated", "dm me",
    "book a call", "scaled to", "grow profits", "i'll share how",
]

# Pure LinkedIn boilerplate -> the snippet carries no real data -> skip.
BOILERPLATE_SIGNALS = [
    "1 billion members", "manage your professional identity",
    "professional community of 1 billion", "world's largest professional community",
    "build and engage with your professional network",
]

# Explicit denylist safety net for famous unicorns / public companies whose
# founders keep ranking highest in DuckDuckGo.
UNICORN_DENYLIST = [
    "shopify", "netflix", "squarespace", "browserstack", "handshake",
    "cursor", "anysphere", "workday", "adobe", "stripe", "notion", "figma",
    "canva", "airtable", "datadog", "snowflake", "uplight", "echosign",
    "linkedin",  # matched only as an employer ("Co-Founder, LinkedIn"), see guard
]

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
# Grouped by vertical: 6 Tech/SaaS · 7 SMB · 7 Ecom Brand
#
# TARGETING: pull toward EARLY-STAGE. Generic "founder saas" ranks the most
# famous (= biggest) profiles first, so every query injects stage language
# (seed/pre-seed/stealth/bootstrapped/building) and excludes scale/fame
# signals via the shared EXCL suffix below.
#
# DDG NOTE: search quality degrades sharply with too many boolean operators.
# Keep negatives surgical — ~3-4 per query. The deeper disqualification
# happens later at scoring time (DISQUALIFY_SIGNALS etc.), not here.
_EXCL = '-recruiter -"series b" -"series c" -investor -acquired'

TECH_QUERIES = [
    f'site:linkedin.com/in "founder" OR "co-founder" "saas" OR "software" "seed" OR "pre-seed" OR "stealth" {_EXCL}',
    f'site:linkedin.com/in "co-founder" "b2b saas" OR "b2b software" "bootstrapped" OR "early-stage" OR "building" {_EXCL}',
    f'site:linkedin.com/in "founder" "bootstrapped" OR "indie hacker" OR "solo founder" OR "self-funded" {_EXCL} -"series a"',
    f'site:linkedin.com/in "founder" "ai startup" OR "ai app" "pre-seed" OR "seed" OR "building" {_EXCL} -"series a"',
    f'site:linkedin.com/in "founder" "fintech" OR "healthtech" OR "edtech" "seed" OR "stealth" OR "early-stage" {_EXCL}',
    f'site:linkedin.com/in "founder" "just launched" OR "building in public" OR "stealth mode" startup {_EXCL} -"series a"',
]

SMB_QUERIES = [
    f'site:linkedin.com/in "small business owner" "family-owned" OR "local business" OR "owner-operator" {_EXCL}',
    f'site:linkedin.com/in "shop owner" OR "boutique owner" OR "store owner" "small business" {_EXCL}',
    f'site:linkedin.com/in "owner" OR "founder" "creative agency" OR "design studio" "small" OR "boutique" {_EXCL}',
    f'site:linkedin.com/in "founder" OR "owner" "wellness" OR "fitness" OR "health" "small business" OR "studio" {_EXCL}',
    f'site:linkedin.com/in "founder" OR "owner" "fashion" OR "apparel" OR "clothing" "small brand" OR "independent" {_EXCL}',
    f'site:linkedin.com/in "founder" OR "owner" "cafe" OR "bakery" OR "restaurant" "local" OR "independent" {_EXCL} -chain',
    f'site:linkedin.com/in "owner" OR "founder" "coaching" OR "consulting" "solopreneur" OR "small business" {_EXCL}',
]

ECOM_QUERIES = [
    f'site:linkedin.com/in "founder" OR "owner" "shopify" OR "ecommerce" "small brand" OR "bootstrapped" OR "just launched" {_EXCL}',
    f'site:linkedin.com/in "founder" "direct to consumer" OR "dtc brand" "early-stage" OR "building" OR "new brand" {_EXCL}',
    f'site:linkedin.com/in "founder" OR "owner" "shopify store" OR "shopify brand" "indie" OR "independent" OR "small" {_EXCL}',
    f'site:linkedin.com/in "founder" "beauty" OR "skincare" OR "cosmetics" "new brand" OR "just launched" OR "indie" {_EXCL}',
    f'site:linkedin.com/in "founder" OR "owner" "subscription box" OR "subscription brand" "early" OR "new" {_EXCL}',
    f'site:linkedin.com/in "founder" OR "owner" "consumer goods" OR "CPG" "emerging brand" OR "indie" OR "small" {_EXCL}',
    f'site:linkedin.com/in "founder" OR "owner" "pet" OR "home decor" OR "lifestyle" "indie brand" OR "small brand" {_EXCL}',
]


def clean_primary(s: str) -> str:
    """Strip DuckDuckGo result contamination.

    The ddgs library frequently concatenates several OTHER search results onto a
    profile's title/snippet after an ellipsis — e.g. a café owner's title ends
    with '...Bozoma Saint John, Netflix Executive...'. That bleed corrupts
    parsing, disqualification, and personalization. Keep only the primary result
    (text before the first ellipsis), but never cut so early we lose the
    headline."""
    s = s or ""
    for marker in ("...", "…"):
        idx = s.find(marker)
        if idx > 30:
            return s[:idx].strip()
    return s


def _interleave(*lists):
    """Round-robin merge so every vertical is represented even for small caps.
    Order becomes Tech, SMB, Ecom, Tech, SMB, Ecom, ... Critical: find_leads
    walks queries in order and stops at the daily cap, so a flat (grouped) list
    would exhaust the cap on Tech queries and never reach SMB/Ecom."""
    from itertools import zip_longest
    merged = []
    for group in zip_longest(*lists):
        merged.extend(q for q in group if q)
    return merged


# Interleaved across verticals: 6 Tech · 7 SMB · 7 Ecom = 20 queries.
SEARCH_QUERIES = _interleave(TECH_QUERIES, SMB_QUERIES, ECOM_QUERIES)

# Signals that indicate a large enterprise (used to disqualify leads at scoring time)
ENTERPRISE_SIZE_SIGNALS = ["501-1000", "1001-5000", "5001-10000", "10001+", "1000+", "10000+"]

MAX_FOLLOWER_COUNT = 15000  # Very high follower counts proxy for big-company execs

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
