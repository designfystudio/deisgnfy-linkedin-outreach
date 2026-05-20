# Workflow: LinkedIn Lead Generation

**Objective:** Build a daily pipeline of 10–25 scored, enriched LinkedIn prospects for Designfy Studio with AI-generated outreach messages, synced to Google Sheets.

**Trigger:** Run daily or on demand.

---

## Inputs Required

- `GEMINI_API_KEY` in `.env` (free from aistudio.google.com — no credit card needed)
- Internet connection
- No other API keys required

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
- Stores score + breakdown JSON in DB
- No API calls — fully local computation

**Scoring weights:**
| Signal | Points |
|---|---|
| Founded < 2 years ago | 25 |
| Actively hiring / growing | 20 |
| Brand score ≤ 2 | 20 |
| Recent launch/rebrand post | 20 |
| Industry match | 15 |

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
| `EnvironmentError: GEMINI_API_KEY not set` | Add key to `.env` — get free key at aistudio.google.com |
| DuckDuckGo returns no results | Wait 2-3 minutes and retry — DDG rate limits aggressive scrapers |
| Name/title parsing is wrong | Edit `raw_title` field in DB manually, then run `python main.py enrich` |
| Gemini JSON parse error | Re-run `python main.py messages` — Gemini occasionally wraps JSON in markdown |
| Website scraping times out | Normal for slow/blocked sites — lead gets brand_score=1 automatically |
| DDG finds irrelevant profiles | Tighten `SEARCH_QUERIES` in `config.py` |

---

## Cost Estimate (20 leads/day)

| Service | Cost |
|---|---|
| DuckDuckGo search | **Free** |
| Profile enrichment (snippet parsing) | **Free** |
| Website scraping (requests + bs4) | **Free** |
| Gemini API (20 brand + 20 messages) | **Free** (within 1500/day limit) |
| **Total per day** | **$0.00** |
