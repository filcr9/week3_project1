from __future__ import annotations
import re
from datetime import date, datetime
from calendar import month_name
from .contracts import ContractError

MONTHS = {m.lower(): i for i, m in enumerate(month_name) if m}
MONTHS.update({m[:3].lower(): i for i, m in enumerate(month_name) if m})

def _source_has(text: str, phrase: str, label: str) -> None:
    if phrase != "unknown" and phrase.casefold() not in text.casefold():
        raise ContractError(f"{label} must appear verbatim in source email")

def parse_dates(phrase: str, received_at: str) -> tuple[str | None, str | None]:
    if phrase == "unknown":
        return None, None
    # ISO date or range (YYYY-MM-DD to YYYY-MM-DD)
    iso = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", phrase)
    if iso:
        try:
            dates = [date.fromisoformat(x).isoformat() for x in iso]
        except ValueError:
            return None, None
        return dates[0], dates[-1]
    # Day range with a written month, optionally year: 12-15 June 2026
    match = re.search(r"\b(\d{1,2})\s*(?:-|to|through)\s*(\d{1,2})\s+([A-Za-z]+)(?:\s+(\d{4}))?\b", phrase, re.I)
    if match:
        d1, d2, mon, yr = match.groups()
        month = MONTHS.get(mon.lower())
        year = int(yr) if yr else datetime.fromisoformat(received_at.replace("Z", "+00:00")).year
        if month:
            try:
                return date(year, month, int(d1)).isoformat(), date(year, month, int(d2)).isoformat()
            except ValueError:
                return None, None
    # Written single dates are represented as a one-day trip.
    match = re.search(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b", phrase)
    if match:
        day, mon, yr = match.groups(); month = MONTHS.get(mon.lower())
        if month:
            try:
                d = date(int(yr), month, int(day)).isoformat(); return d, d
            except ValueError:
                return None, None
    return None, None

def parse_travellers(phrase: str) -> int | None:
    if phrase == "unknown": return None
    match = re.search(r"\b\d+\b", phrase)
    if match: return int(match.group()) if int(match.group()) > 0 else None
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
    for word, number in words.items():
        if re.search(rf"\b{word}\b", phrase, re.I): return number
    return None

def parse_budget(phrase: str) -> float | None:
    if phrase == "unknown": return None
    match = re.search(r"\d[\d,]*(?:\.\d{1,2})?", phrase)
    if not match: return None
    amount = float(match.group().replace(",", ""))
    return amount if amount >= 0 else None

def make_lead(email: dict, extraction: dict) -> dict:
    original = f"{email['subject']}\n{email['body']}"
    # Guard the entire model reply against invented numeric and date facts, not only
    # the dedicated extraction fields.
    model_text = " ".join(extraction.values())
    number_pattern = r"\b(?:\d+(?:[,.]\d+)?|one|two|three|four|five|six|seven|eight|nine|ten)\b"
    for token in re.findall(number_pattern, model_text, re.I):
        if not re.search(rf"(?<!\d){re.escape(token)}(?!\d)", original):
            if not re.search(rf"\b{re.escape(token)}\b", original, re.I):
                raise ContractError(f"LLM number {token!r} does not appear in source email")
    month_names = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    date_pattern = rf"\b(?:\d{{1,2}}(?:-\d{{1,2}})?\s+{month_names}(?:\s+\d{{4}})?|\d{{4}}-\d{{2}}-\d{{2}})\b"
    for token in re.findall(date_pattern, model_text, re.I):
        if token.casefold() not in original.casefold():
            raise ContractError(f"LLM date phrase {token!r} does not appear in source email")
    for field in ("travel_dates_text", "travellers_text", "budget_text"):
        _source_has(original, extraction[field], field)
    if extraction["destination"] != "unknown":
        _source_has(original, extraction["destination"], "destination")
    start, end = parse_dates(extraction["travel_dates_text"], email["received_at"])
    count = parse_travellers(extraction["travellers_text"])
    budget = parse_budget(extraction["budget_text"])
    # Numeric facts emitted by the model must be present in their quoted source phrase.
    for fact, source_phrase in ((count, extraction["travellers_text"]), (budget, extraction["budget_text"])):
        if fact is not None and not re.search(rf"(?<!\d){re.escape(str(int(fact) if float(fact).is_integer() else fact))}(?!\d)", source_phrase.replace(",", "")):
            if not any(w in source_phrase.casefold() for w in ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")):
                raise ContractError("normalized number is not supported by source phrase")
    status = "Ready" if start and end and count is not None and extraction["destination"] != "unknown" else "Needs follow-up"
    return {"email_id": email["email_id"], "thread_id": email.get("thread_id"), "destination": extraction["destination"],
      "travel_dates_text": extraction["travel_dates_text"], "start_date": start, "end_date": end,
      "travellers_text": extraction["travellers_text"], "travellers_count": count,
      "budget_text": extraction["budget_text"], "budget_amount": budget, "trip_type": extraction["trip_type"],
      "special_requests": extraction["special_requests"], "summary": extraction["summary"], "status": status,
      "source_received_at": email["received_at"]}
