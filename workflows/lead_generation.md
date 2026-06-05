# Workflow: LinkedIn Lead Generation

**Objective:** Build a daily pipeline of 10–25 scored, enriched LinkedIn prospects for Designfy Studio with AI-generated outreach messages, synced to Google Sheets.

**Trigger:** Run daily or on demand.

---

## Inputs Required

- `GROQ_API_KEY` in `.env` (free from console.groq.com — no credit card needed). Used for brand scoring and message generation.
- Internet connection
- No other API keys required (DuckDuckGo search + BeautifulSoup scraping are key-free)

## Expected Outputs

- `leads.db` — updated SQLite database with all lead data
- `.tmp/leads_export.csv` — latest export ready for Google Sheets
- Google Sheet — live CRM updated via Google Drive MCP

---

## Steps

### Step 1 — Find Leads
```
python main.py find
```
- Searches LinkedIn profiles via **DuckDuckGo** (free, no API key)
- Stores raw title and snippet from each result for enrichment
- Adds new URLs to `leads.db` (deduplicates automatically)
- Target: 10–25 new profiles per run

**Edge cases:**
- If DDG returns no results → try again after a few minutes (rate limiting)
- If results look irrelevant → refine `SEARCH_QUERIES` in `config.py`
- DDG has a 2-second delay between queries built in to avoid rate limiting

### Step 2 — Enrich Leads
```
python main.py enrich
```
- Parses name, title, company, location from the stored DDG search snippets (free, no API)
- Does a secondary DDG search per lead to find the company website
- Infers industry from keywords in the title/snippet

**Edge cases:**
- Name/title parsing may be imperfect for unusual LinkedIn title formats — check DB occasionally
- Company website lookup can be skipped if company name is ambiguous
- No API calls here — fully free

### Step 3 — Score Brand Quality
```
python main.py brand
```
- **requests + BeautifulSoup** scrapes each company homepage (free)
- **Gemini** rates brand 1–5 with a one-line reason
- Leads with no website default to brand_score=1 (most likely to need design help)

**Edge cases:**
- If website is blocked or times out → defaults to score 1
- If Gemini can't parse sparse content → returns score 1 with note

### Step 4 — Score Leads
```
python main.py score
```
- Calculates 0–100 score from 5 weighted signals
- **Disqualifies off-ICP leads first** (`status='skipped'`, score 0): Series A+ / public / acquired, $100M+ / 7-figure+ revenue, big teams, 20+ yr tenure, investors/advisors/VCs, service agencies, known unicorns (denylist), and LinkedIn boilerplate-only snippets
- Stores score + breakdown JSON in DB
- No API calls — fully local computation
- `python main.py score --rescore` re-scores leads already scored (resets un-engaged leads first) — useful after tuning `config.py`

**Scoring weights** (all read from the DDG snippet text — see learning note below):
| Signal | Points |
|---|---|
| Early-stage language (seed/pre-seed/stealth/building/bootstrapped) | 30 |
| Genuine founder/owner role | 20 |
| Brand score ≤ 2 (website actually scraped) | 20 |
| Small-scale (low connections / small team) | 15 |
| Industry match | 15 |

> **⚠️ Key learning — score from snippet language, not structured fields.**
> LinkedIn `/in/` DuckDuckGo snippets contain **no** founded-year ("founded 2021")
> or employee-count ("11-50 employees"). The original weights leaned 45% on exactly
> those two regex-extracted fields, so they scored 0 for **every** lead and famous
> unicorn founders (Shopify, Netflix, Squarespace…) slipped through. Score on the
> *stage language* that actually appears in the snippet, and disqualify scale/fame
> signals explicitly. All keyword lists live in `config.py`.

### Step 4b — Purge off-ICP leads
```
python main.py purge          # deletes status='skipped' leads (asks to confirm)
python main.py purge -y        # no prompt
```
Run after scoring to clear out disqualified leads before re-finding fresh ones.

### Step 5 — Generate Outreach Messages
```
python main.py messages
```
- **Gemini** writes a connection request note (≤ 300 chars) and a follow-up DM
- Prioritises highest-scored leads first
- References specific details: company stage, brand quality, recent activity

**Edge cases:**
- If Gemini returns malformed JSON → error logged, lead skipped, retry manually
- If GEMINI_API_KEY missing → EnvironmentError
- Free tier limit: 15 requests/minute — for 20 leads this runs in ~2 min total

### Step 6 — Export + Sync to Google Sheets
```
python main.py sync
```
Then tell Claude Code: *"Sync `.tmp/leads_export.csv` to Google Sheets"*

Claude Code uses the Google Drive MCP to:
1. Read the CSV
2. Create or update the Google Sheet with all lead data

**Sheet structure:**
- Columns A–K: Lead info (name, title, company, website, industry, size, founded, location, headline, followers, recent post)
- Columns L–Q: Scores (overall, brand score, brand note, 5 breakdown columns)
- Columns R–S: Outreach messages (connection note, DM)
- Columns T–V: Status (status, added on, updated)

### Step 7 — Check Stats
```
python main.py status
```
Shows pipeline health: total, enriched, scored, messaged, replied, converted, avg score.

---

## Full Pipeline (Single Command)
```
python main.py run
```
Runs all steps in sequence. Use `--limit N` to cap each stage.

---

## Marking Status Updates
When a lead replies or converts:
```
python main.py mark https://linkedin.com/in/username --status replied
python main.py mark https://linkedin.com/in/username --status converted
```

Valid statuses: `new`, `messaged`, `replied`, `converted`

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `EnvironmentError: GROQ_API_KEY not set` | Add key to `.env` — get free key at console.groq.com |
| DuckDuckGo returns no results | Wait 2-3 minutes and retry — DDG rate limits aggressive scrapers |
| Name/title parsing is wrong | Edit `raw_title` field in DB manually, then run `python main.py enrich` |
| Groq JSON parse error | Re-run `python main.py messages` — the model occasionally wraps JSON in markdown |
| Leads still skew too senior/large | Tighten `DISQUALIFY_SIGNALS` / `EARLY_STAGE_KEYWORDS` in `config.py`, then `python main.py score --rescore` |
| Website scraping times out | Normal for slow/blocked sites — lead gets brand_score=1 automatically |
| DDG finds irrelevant profiles | Tighten `SEARCH_QUERIES` in `config.py` |

---

## Cost Estimate (20 leads/day)

| Service | Cost |
|---|---|
| DuckDuckGo search | **Free** |
| Profile enrichment (snippet parsing) | **Free** |
| Website scraping (requests + bs4) | **Free** |
| Groq API (20 brand + 20 messages) | **Free** (within 14,400 req/day limit) |
| **Total per day** | **$0.00** |
