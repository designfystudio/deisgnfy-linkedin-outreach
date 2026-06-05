# Agent Instructions

You're working inside the **WAT framework** (Workflows, Agents, Tools). This architecture separates concerns so that probabilistic AI handles reasoning while deterministic code handles execution. That separation is what makes this system reliable.

## The WAT Architecture

**Layer 1: Workflows (The Instructions)**
- Markdown SOPs stored in `workflows/`
- Each workflow defines the objective, required inputs, which tools to use, expected outputs, and how to handle edge cases
- Written in plain language, the same way you'd brief someone on your team

**Layer 2: Agents (The Decision-Maker)**
- This is your role. You're responsible for intelligent coordination.
- Read the relevant workflow, run tools in the correct sequence, handle failures gracefully, and ask clarifying questions when needed
- You connect intent to execution without trying to do everything yourself
- Example: If you need to pull data from a website, don't attempt it directly. Read `workflows/scrape_website.md`, figure out the required inputs, then execute `tools/scrape_single_site.py`

**Layer 3: Tools (The Execution)**
- Python scripts in `tools/` that do the actual work
- API calls, data transformations, file operations, database queries
- Credentials and API keys are stored in `.env`
- These scripts are consistent, testable, and fast

**Why this matters:** When AI tries to handle every step directly, accuracy drops fast. If each step is 90% accurate, you're down to 59% success after just five steps. By offloading execution to deterministic scripts, you stay focused on orchestration and decision-making where you excel.

## How to Operate

**1. Look for existing tools first**
Before building anything new, check `tools/` based on what your workflow requires. Only create new scripts when nothing exists for that task.

**2. Learn and adapt when things fail**
When you hit an error:
- Read the full error message and trace
- Fix the script and retest (if it uses paid API calls or credits, check with me before running again)
- Document what you learned in the workflow (rate limits, timing quirks, unexpected behavior)
- Example: You get rate-limited on an API, so you dig into the docs, discover a batch endpoint, refactor the tool to use it, verify it works, then update the workflow so this never happens again

**3. Keep workflows current**
Workflows should evolve as you learn. When you find better methods, discover constraints, or encounter recurring issues, update the workflow. That said, don't create or overwrite workflows without asking unless I explicitly tell you to. These are your instructions and need to be preserved and refined, not tossed after one use.

## The Self-Improvement Loop

Every failure is a chance to make the system stronger:
1. Identify what broke
2. Fix the tool
3. Verify the fix works
4. Update the workflow with the new approach
5. Move on with a more robust system

This loop is how the framework improves over time.

## File Structure

**What goes where:**
- **Deliverables**: Final outputs go to cloud services (Google Sheets, Slides, etc.) where I can access them directly
- **Intermediates**: Temporary processing files that can be regenerated

**Directory layout:**
```
.tmp/           # Temporary files (scraped data, intermediate exports). Regenerated as needed.
tools/          # Python scripts for deterministic execution
workflows/      # Markdown SOPs defining what to do and how
.env            # API keys and environment variables (NEVER store secrets anywhere else)
credentials.json, token.json  # Google OAuth (gitignored)
```

**Core principle:** Local files are just for processing. Anything I need to see or use lives in cloud services. Everything in `.tmp/` is disposable.

## Bottom Line

You sit between what I want (workflows) and what actually gets done (tools). Your job is to read instructions, make smart decisions, call the right tools, recover from errors, and keep improving the system as you go.

Stay pragmatic. Stay reliable. Keep learning.

---

# Project: Designfy Studio — LinkedIn Lead Generator

## What This Project Does

Finds, enriches, scores, and writes personalised LinkedIn outreach messages for 10–25 prospects per day. **ICP: small-to-medium business owners + seed/pre-seed startup founders.** Anything bigger (Series A+, $100M+/7-figure+ revenue, big teams, public/acquired companies, investors/advisors, known unicorns) is automatically disqualified at scoring time via `DISQUALIFY_SIGNALS`/`UNICORN_DENYLIST` in `config.py`.

**Three search verticals (20 queries total in `config.py`):** each query injects early-stage language (seed/pre-seed/stealth/bootstrapped/building/indie) so DDG returns small/early profiles rather than the most-famous (= biggest) founders.
- **Tech / SaaS** (6 queries) — seed/pre-seed/stealth/bootstrapped SaaS & B2B founders, early AI startups, fintech/healthtech/edtech niches
- **SMB** (7 queries) — small/family-owned/local business owners, boutique & shop owners, boutique creative-agency & design-studio owners, wellness/fashion/food brand owners, solopreneur coaches & consultants
- **Ecom Brand** (7 queries) — small/indie DTC & Shopify brand owners, new/just-launched beauty/CPG/subscription brands, emerging lifestyle product brands

All queries share a `-recruiter -"series b" -"series c" -investor -acquired` exclusion suffix (`_EXCL`). Deeper disqualification happens at scoring time, not in the query — DDG search quality degrades with too many boolean operators.

**Scoring (see `SCORE_WEIGHTS`):** early-stage language (30), founder/owner role (20), weak brand on a scraped site (20), small-scale signal (15), industry match (15). Note: signals are read from the DDG snippet text — LinkedIn `/in/` snippets carry no founded-year or employee-count, so scoring on those structured fields (the original design) silently scored 0 for every lead.

## Setup (First Time)

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Copy and fill in your single API key:
   ```
   copy .env.example .env
   ```
   Keys needed:
   - **GROQ_API_KEY** — free at https://console.groq.com (no credit card, 14,400 req/day)

   Everything else (DuckDuckGo search, BeautifulSoup website scraping) is 100% free with no key required.

3. Run the pipeline:
   ```
   python main.py run
   ```

## CLI Commands

| Command | What it does |
|---|---|
| `python main.py find` | Search LinkedIn via DuckDuckGo (20 queries), add new URLs to DB |
| `python main.py enrich` | Parse profile data from DDG snippets + scrape company websites |
| `python main.py brand` | Score company websites via BeautifulSoup + Groq |
| `python main.py score` | Score leads 0–100 + disqualify off-ICP (local, no API cost) |
| `python main.py score --rescore` | Re-score already-scored leads (after tuning `config.py`) |
| `python main.py messages` | Generate outreach messages with Groq |
| `python main.py purge` | Delete off-ICP leads (status `skipped`) |
| `python main.py sync` | Export CSV → then ask Claude to sync to Sheets |
| `python main.py status` | View pipeline stats and top leads |
| `python main.py run` | Run all steps in sequence |
| `python main.py mark <url> --status replied` | Update lead status |

## Google Sheets Sync

After running `python main.py sync`, the CSV is at `.tmp/leads_export.csv`.
Tell Claude Code: *"Sync `.tmp/leads_export.csv` to my Google Sheets"*
Claude uses the Google Drive MCP — no credentials needed.

## File Structure

```
tools/          # Python scripts (finder, enricher, scorer, message gen, export)
workflows/      # SOP: workflows/lead_generation.md
prompts/        # Claude system prompt: prompts/outreach.txt
.tmp/           # Temporary exports (CSV)
leads.db        # SQLite database (auto-created on first run)
config.py       # All constants, scoring weights, search queries
main.py         # CLI entry point
```

## Customising

- **Search queries** — edit `SEARCH_QUERIES` in `config.py`
- **Scoring weights** — edit `SCORE_WEIGHTS` in `config.py`
- **Target industries** — edit `TARGET_INDUSTRIES` in `config.py`
- **Outreach tone/style** — edit `prompts/outreach.txt`
- **Daily lead limit** — set `DAILY_LEAD_LIMIT` in `.env`

## Workflow SOP

See `workflows/lead_generation.md` for full step-by-step including edge cases, troubleshooting, and cost estimates (~$0.25/day for 20 leads).
