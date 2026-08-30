# Northstar Homes — AI Sales Agent

Conversational AI sales agent for the fictional **Northstar One** project (Sector 79, Gurugram).
FastAPI backend, one system prompt that works for both chat and voice, simulated site-visit
booking, and post-conversation lead analytics.

The interesting file is **[`prompt.md`](prompt.md)** — that's the actual deliverable. Everything
else is the thinnest harness that lets you talk to it.

## Demo

![Conversation](docs/01-conversation.jpg)

Hinglish in, Hinglish out; refuses what it doesn't know; no invented discount.
More: [booking failure and recovery](docs/02-booking.jpg) · [analytics output](docs/03-analytics.jpg)

## Run

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then put your key in it
uvicorn main:app --reload
```

Open http://localhost:8000, chat, then hit **End & get analytics**.

### The key

Any OpenAI-compatible endpoint works — set three env vars. The default is Google AI Studio's
free tier (`gemini-3.6-flash`); get a key at https://aistudio.google.com/apikey.
`.env.example` also lists Groq, OpenRouter, OpenAI and Anthropic settings.

## Tests

```bash
python test_bot.py --offline   # booking system only, no API key needed
python test_bot.py             # + 9 conversation scenarios against the live model
```

Each scenario prints **input → expected behaviour → actual output**, followed by the analytics
JSON for that conversation. Covered: Hinglish pricing, hallucination guard, price objection,
cross-turn memory, busy customer, do-not-contact, human escalation, booking failure and recovery,
off-topic questions.

## How it's put together

```
prompt.md    the system prompt (the assignment)
agent.py     LLM loop + book_site_visit tool + analytics extraction
main.py      3 FastAPI routes: GET / , POST /chat , POST /end/{session_id}
static/      one-file chat UI
test_bot.py  test cases
```

**Memory** — the full message list per `session_id` is kept in a dict and replayed on every turn,
so the model sees everything the customer has said. The prompt forbids re-asking anything already
answered.

**Booking** — `book_site_visit` is a simulated system with deterministic failures so failure
handling is actually testable: invalid phone, past date, and *the site is closed on Tuesdays*.
On failure it returns alternative dates; the prompt tells the agent to apologise briefly, offer
those alternatives, retry once, and escalate to a human callback rather than retry forever.
It may never claim a booking the tool didn't confirm.

**Analytics** — `POST /end/{id}` runs a second, temperature-0 extraction pass over the transcript
and returns a CRM record: name, phone, language, configuration, budget, purpose, timeline,
funding, interest level (hot/warm/cold/opted-out), objections, unanswered questions,
site-visit status and details, follow-up required + when, human escalation, do-not-contact,
and a summary. Anything the customer never said comes back `null` rather than guessed.

## Prompt approach

- **One prompt, both channels.** Voice is the tighter constraint, so the prompt is written to it:
  1–3 sentences, under ~40 words, no markdown or emoji, spoken-form numbers ("one crore
  thirty-five lakh"), one question per turn. That reads fine in chat too.
- **A closed fact table.** The prompt states the six known facts and then says explicitly that
  the table is the *complete* extent of the agent's knowledge, with a named list of the things it
  will be asked and must not invent (possession, RERA, carpet area, EMI, offers, inventory).
  A generic "don't hallucinate" doesn't survive a customer asking twice; a named list does.
- **Language by mirroring, including script.** Hindi in Devanagari gets Devanagari back,
  romanised gets romanised, Hinglish gets Hinglish — detected from the *latest* message, never
  announced, and English loanwords Indians actually use are kept in English.
- **Situations, not rules.** Each hard case (busy, not interested, call later, opt-out, angry,
  off-topic, escalation, booking failure) gets its own short section with a sample line, because
  what matters is the *shape* of the reply, not a policy statement.
- **Opt-out overrides everything**, including a booking in progress. Escalation is immediate and
  unresisted — asking for a human is a signal to stop selling.
- **Qualification is paced.** At most one qualifying question per turn, always after giving the
  customer something useful, never as a form.

## Assumptions

- Sales rep persona "Aarav"; admits to being an AI if seriously asked.
- Booking is simulated in-process — no real CRM or calendar.
- Analytics is generated on demand at `/end`, not automatically on idle timeout.
- Site closed Tuesdays is invented purely to make failure handling demonstrable.

## Known limitations

- Sessions live in a process dict — restart loses them. Redis if this ever runs on more than one worker.
- No auth, no rate limiting, no persistence of bookings or analytics.
- Hindi/Hinglish quality is the base model's, and the gap is visible. Gemini 3.6 Flash produced
  "1.4 crore budget mein hamara 2 BHK perfectly fit ho jayega"; Groq's gpt-oss-120b managed only
  "Aapka budget 1.4 crore hai, 2 BHK 1.35 crore se start hota hai". gpt-oss also occasionally
  concatenates two draft replies into one turn. Both pass the behavioural tests; Gemini reads better.
- Google's free tier allows 20 requests/day, which is under one full test run. Groq's is far
  more generous — use it for testing, Gemini for the demo.
- No programmatic output validation. Every behavioural guardrail (no invented prices, no claimed
  bookings, opt-out handling) is enforced by the prompt, not by code that inspects the reply.
  A price/claim post-filter in `reply()` would be the first thing to add for production.
- Conversation history is replayed in full — long chats will need summarisation eventually.
- Not wired to a real voice stack; the prompt is written for it (short turns, speakable numbers,
  no markdown) but STT/TTS latency and barge-in aren't handled here.

## AI tools used

Claude Code for scaffolding, prompt drafting and the test harness.
