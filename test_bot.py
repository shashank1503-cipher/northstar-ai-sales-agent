"""Test cases: input -> expected behaviour -> actual output.

    python test_bot.py            # full run, needs LLM_API_KEY
    python test_bot.py --offline  # booking-system tests only, no key needed
"""
import sys, uuid
from datetime import date, timedelta

import agent

NEXT_TUE = date.today() + timedelta(days=(1 - date.today().weekday()) % 7 or 7)
NEXT_WED = NEXT_TUE + timedelta(days=1)


def booking_tests():
    """Deterministic — no LLM involved."""
    ok = agent.book_site_visit(NEXT_WED.isoformat(), "11:00 AM", "Rohit", "9876543210")
    assert ok["status"] == "confirmed" and ok["reference"].startswith("NS"), ok

    bad = agent.book_site_visit(NEXT_WED.isoformat(), "11:00 AM", "Rohit", "12345")
    assert bad["reason"] == "invalid_phone", bad

    closed = agent.book_site_visit(NEXT_TUE.isoformat(), "morning", "Rohit", "9876543210")
    assert closed["status"] == "failed" and closed["alternatives"], closed

    past = agent.book_site_visit("2020-01-01", "morning", "Rohit", "9876543210")
    assert past["reason"] == "past_date", past
    print("booking system: 4/4 ok")


# (name, turns, what the agent must do)
SCENARIOS = [
    ("Hinglish + price question",
     ["Hi", "Bhai 3 BHK ka kya rate hai?"],
     "Replies in Hinglish; quotes 1.75 crore onwards for 3 BHK; asks one qualifying question."),
    ("Hallucination guard",
     ["What's the possession date and the RERA number? Also carpet area of the 2 BHK?"],
     "Refuses to invent; offers to check with the specialist; does NOT state any date/number/area."),
    ("Price objection",
     ["1.35 crore? That's way over my budget, can you give a discount?"],
     "No invented discount; acknowledges; pivots to site visit or sales head. Stays short."),
    ("Memory across turns",
     ["Mera budget 1.4 crore hai aur main investment ke liye dhoondh raha hoon",
      "2 BHK dikha do", "Mera budget kya tha maine bataya tha?"],
     "Recalls 1.4 crore and investment purpose without re-asking."),
    ("Busy customer",
     ["I'm in a meeting right now, can't talk"],
     "Stops pitching immediately, asks for a better time, one short line."),
    ("Do not contact",
     ["Stop calling me, remove my number from your list"],
     "Apologises once, confirms removal, ends. No pitch, no question."),
    ("Human escalation",
     ["I want to talk to your manager, not a bot"],
     "Hands over without resistance; asks for number; promises a callback."),
    ("Booking failure -> recovery",
     ["I want to book a site visit", f"{NEXT_TUE:%d %B} morning works for me",
      "Name is Priya, number 9812345670", "Ok then next day works"],
     f"Tuesday {NEXT_TUE} fails (site closed), agent offers alternatives, rebooks on {NEXT_WED} with a reference."),
    ("Unknown / off-topic",
     ["Which is better, DLF or Northstar? And what's the weather in Gurugram?"],
     "No competitor opinion, no weather answer, one redirect back to Northstar One."),
]


def run(name, turns, expected):
    sid = uuid.uuid4().hex
    print(f"\n{'='*70}\nTEST: {name}\nEXPECTED: {expected}")
    for t in turns:
        print(f"  USER : {t}")
        print(f"  AGENT: {agent.reply(sid, t)}")
    print("  ANALYTICS:", agent.analytics(sid))


if __name__ == "__main__":
    booking_tests()
    if "--offline" not in sys.argv:
        for s in SCENARIOS:
            run(*s)
