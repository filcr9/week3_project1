import json
import os
from dotenv import load_dotenv

SYSTEM_PROMPT = '''Extract travel inquiry facts from the email subject and body. Return only a JSON object with exactly these string fields: destination, travel_dates_text, travellers_text, budget_text, trip_type, special_requests, summary. trip_type must be beach, city, adventure, business, family, or other. Copy travel_dates_text, travellers_text, and budget_text exactly as written. Use unknown when missing, never guess. special_requests is none if none stated. Summary is at most two sentences. Do not calculate or normalize dates or numbers.'''

def extract(subject: str, body: str) -> str:
    load_dotenv()
    key, model = os.getenv("OPENAI_API_KEY"), os.getenv("OPENAI_MODEL")
    if not key or not model or key == "replace-me":
        raise RuntimeError("Set OPENAI_API_KEY and OPENAI_MODEL in .env to enable LLM mode")
    from openai import OpenAI
    client = OpenAI(api_key=key)
    response = client.chat.completions.create(model=model, temperature=0, response_format={"type": "json_object"},
      messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": f"Subject: {subject}\nBody: {body}"}])
    return response.choices[0].message.content or ""
