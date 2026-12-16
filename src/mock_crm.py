from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from typing import Optional

app = FastAPI(title="Synthetic Mock CRM")
LEADS: dict[str, dict] = {}
THREADS: dict[str, str] = {}

class Lead(BaseModel):
    email_id: str
    thread_id: Optional[str] = None
    destination: str
    travel_dates_text: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    travellers_text: str
    travellers_count: Optional[int] = None
    budget_text: str
    budget_amount: Optional[float] = None
    trip_type: str
    special_requests: str
    summary: str
    status: str
    source_received_at: str

@app.post("/leads")
def upsert_lead(lead: Lead, authorization: Optional[str] = Header(default=None)):
    # Optional mock auth supports testing auth failure without imposing credentials in local development.
    required = False
    if required and authorization != "Bearer mock-token": raise HTTPException(401, "unauthorized")
    data = lead.model_dump()
    key = THREADS.get(data["thread_id"]) if data.get("thread_id") else None
    if key is None: key = data["email_id"]
    LEADS[key] = {"lead_id": key, **data}
    if data.get("thread_id"): THREADS[data["thread_id"]] = key
    return LEADS[key]

@app.get("/leads")
def list_leads(): return list(LEADS.values())

@app.delete("/leads")
def reset_leads():
    LEADS.clear(); THREADS.clear(); return {"ok": True}
