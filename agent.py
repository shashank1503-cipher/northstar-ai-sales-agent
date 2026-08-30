"""Northstar Homes sales agent: prompt + LLM loop + simulated booking + analytics."""
import json, os, re, uuid
from datetime import date, datetime, timedelta

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# Any OpenAI-compatible endpoint: Gemini, Groq, OpenRouter, OpenAI, Anthropic's compat layer.
client = OpenAI(
    api_key=os.environ.get("LLM_API_KEY", "missing"),
    max_retries=8,  # ponytail: free tiers rate-limit hard; SDK honours Retry-After
    base_url=os.environ.get("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
)
MODEL = os.environ.get("LLM_MODEL", "gemini-3.6-flash")

SYSTEM_PROMPT = open(os.path.join(os.path.dirname(__file__), "prompt.md")).read()

TOOLS = [{
    "type": "function",
    "function": {
        "name": "book_site_visit",
        "description": "Book a site visit at Northstar One. Only call once you have date, time, name and phone.",
        "parameters": {
            "type": "object",
            "properties": {
                "visit_date": {"type": "string", "description": "Visit date as YYYY-MM-DD. Resolve 'tomorrow'/'Saturday' yourself."},
                "time_slot": {"type": "string", "description": "e.g. '11:00 AM' or 'morning'"},
                "name": {"type": "string"},
                "phone": {"type": "string", "description": "10-digit Indian mobile"},
            },
            "required": ["visit_date", "time_slot", "name", "phone"],
        },
    },
}]

BOOKINGS = {}          # ref -> booking
SESSIONS = {}          # session_id -> [messages]   ponytail: dict is fine for one process; Redis if this ever scales


def book_site_visit(visit_date: str, time_slot: str, name: str, phone: str) -> dict:
    """Simulated booking system. Deterministic failures so behaviour is testable."""
    phone = re.sub(r"\D", "", phone or "")[-10:]
    if not re.fullmatch(r"[6-9]\d{9}", phone):
        return {"status": "failed", "reason": "invalid_phone",
                "message": "That doesn't look like a valid 10-digit mobile number."}
    try:
        d = datetime.strptime(visit_date, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return {"status": "failed", "reason": "invalid_date",
                "message": "Could not read the date. Ask the customer for a specific day."}
    if d < date.today():
        return {"status": "failed", "reason": "past_date", "message": "That date is in the past."}
    if d.weekday() == 1:  # site closed Tuesdays for maintenance
        alts = [(d + timedelta(days=n)).isoformat() for n in (1, 2)]
        return {"status": "failed", "reason": "slot_unavailable",
                "message": "The site is closed for maintenance that day.", "alternatives": alts}

    ref = "NS" + uuid.uuid4().hex[:6].upper()
    BOOKINGS[ref] = {"ref": ref, "date": visit_date, "time_slot": time_slot, "name": name, "phone": phone}
    return {"status": "confirmed", "reference": ref, **BOOKINGS[ref]}


def reply(session_id: str, user_message: str) -> str:
    msgs = SESSIONS.setdefault(session_id, [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n\nToday's date is {date.today():%A, %d %B %Y}."}
    ])
    msgs.append({"role": "user", "content": user_message})

    for _ in range(4):  # bounded so a tool loop can never spin
        m = client.chat.completions.create(model=MODEL, messages=msgs, tools=TOOLS, temperature=0.6).choices[0].message
        msgs.append(m.model_dump(exclude_none=True))
        if not m.tool_calls:
            return m.content or ""
        for tc in m.tool_calls:
            result = book_site_visit(**json.loads(tc.function.arguments))
            msgs.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)})
    return "Sorry, let me get our team to call you back on this."


ANALYTICS_PROMPT = """You are a CRM analyst. Read the sales conversation and return ONLY a JSON object:
{"customer_name": string|null, "phone": string|null, "language": "english"|"hindi"|"hinglish"|"mixed",
 "configuration_interest": "2 BHK"|"3 BHK"|"both"|null, "budget": string|null,
 "purpose": "self-use"|"investment"|null, "timeline": string|null, "funding": "loan"|"self-funded"|null,
 "interest_level": "hot"|"warm"|"cold"|"opted-out", "objections": [string],
 "questions_unanswered": [string], "site_visit_status": "booked"|"failed"|"requested"|"not-discussed"|"declined",
 "site_visit_details": string|null, "follow_up_required": boolean, "follow_up_when": string|null,
 "human_escalation_required": boolean, "do_not_contact": boolean, "summary": string}
Use null when the customer never said it. Never guess."""


def analytics(session_id: str) -> dict:
    msgs = SESSIONS.get(session_id, [])
    transcript = "\n".join(
        f"{m['role']}: {m.get('content') or m.get('tool_calls')}" for m in msgs if m["role"] != "system"
    )
    if not transcript.strip():
        return {"error": "no conversation"}
    out = client.chat.completions.create(
        model=MODEL, temperature=0,
        messages=[{"role": "system", "content": ANALYTICS_PROMPT},
                  {"role": "user", "content": transcript}],
    ).choices[0].message.content
    return json.loads(re.search(r"\{.*\}", out, re.S).group())  # models like to wrap JSON in fences
