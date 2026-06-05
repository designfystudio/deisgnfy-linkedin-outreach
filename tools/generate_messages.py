"""
Generate personalised LinkedIn outreach messages using Google Gemini (free tier).
Produces a connection request note (<=300 chars) and a follow-up DM per lead.
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import GROQ_API_KEY
from tools.db import get_leads, update_lead

_PROMPT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts", "outreach.txt")


def _load_system_prompt() -> str:
    with open(_PROMPT_PATH, "r", encoding="utf-8") as f:
        return f.read()


def _build_prompt(lead: dict, system_prompt: str) -> str:
    lines = [
        f"Name: {lead.get('full_name', 'Unknown')}",
        f"Title: {lead.get('title', '')}",
        f"Headline/Snippet: {lead.get('headline', '')}",
        f"Company: {lead.get('company', '')}",
        f"Industry: {lead.get('industry', '')}",
        f"Company size: {lead.get('company_size', 'unknown')}",
        f"Founded year: {lead.get('founded_year', 'unknown')}",
        f"Location: {lead.get('location', '')}",
        f"Brand score: {lead.get('brand_score', 'N/A')}/5 — {lead.get('brand_note', '')}",
        f"Recent activity: {lead.get('recent_post_snippet', 'none')}",
        f"Lead score: {lead.get('score', 0)}/100",
    ]
    context = "\n".join(lines)
    return (
        f"{system_prompt}\n\n"
        f"Write outreach messages for this prospect:\n\n{context}\n\n"
        "Output ONLY valid JSON with keys 'connection_note' and 'dm_message'. No markdown fences."
    )


def generate_messages_for_lead(lead: dict, system_prompt: str) -> tuple[str, str]:
    from tools.groq_client import call_groq

    prompt = _build_prompt(lead, system_prompt)
    raw = call_groq(prompt).strip().strip("`").strip()
    if raw.startswith("json"):
        raw = raw[4:].strip()

    result = json.loads(raw)
    connection_note = result.get("connection_note", "")
    dm_message = result.get("dm_message", "")

    if len(connection_note) > 300:
        connection_note = connection_note[:297] + "..."

    return connection_note, dm_message


def generate_messages_for_all(limit: int = None) -> int:
    if not GROQ_API_KEY:
        raise EnvironmentError("GROQ_API_KEY is not set in .env")

    # status='new' excludes disqualified ('skipped') leads — no point writing
    # outreach (or spending Groq calls) on prospects we've already rejected.
    leads = get_leads(scored=True, messaged=False, status="new")
    leads = sorted(leads, key=lambda x: x.get("score", 0), reverse=True)
    if limit:
        leads = leads[:limit]

    system_prompt = _load_system_prompt()
    count = 0

    for lead in leads:
        try:
            connection_note, dm_message = generate_messages_for_lead(lead, system_prompt)
            update_lead(
                lead["linkedin_url"],
                connection_message=connection_note,
                dm_message=dm_message,
                messaged=1,
            )
            count += 1
        except json.JSONDecodeError as e:
            print(f"  JSON parse error for {lead['linkedin_url']}: {e}")
        except Exception as e:
            print(f"  Error generating messages for {lead['linkedin_url']}: {e}")

    return count


if __name__ == "__main__":
    n = generate_messages_for_all()
    print(f"{n} leads messaged.")
