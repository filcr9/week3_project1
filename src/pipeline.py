from __future__ import annotations
import argparse, json, logging, os
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from .contracts import ContractError, validate_extraction
from .source import load_directory
from .normalization import make_lead
from .crm_client import CRMClient
from .llm import extract

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pipeline")

def run(input_dir: Path, crm_url: str, evidence_dir: Path, no_llm: bool = False) -> None:
    load_dotenv(); evidence_dir.mkdir(parents=True, exist_ok=True)
    client = CRMClient(crm_url, os.getenv("CRM_API_TOKEN"))
    seen: set[str] = set()
    # Read the mock CRM's current source keys so duplicates are blocked across runs too.
    try:
        existing_ids = {row.get("email_id") for row in client.list_leads()} if hasattr(client, "list_leads") else set()
    except Exception as exc:
        log.error("could not read existing CRM records: %s", exc)
        existing_ids = set()
    for path in sorted(input_dir.glob("*.json")):
        raw = None; reply = None; final = None; outcome = "rejected"; error = None
        try:
            email = json.loads(path.read_text(encoding="utf-8"))
            from .contracts import validate_input
            email = validate_input(email)
            if email["email_id"] in seen or email["email_id"] in existing_ids:
                outcome, error = "duplicate", "duplicate source email_id"
                log.info("duplicate source skipped: %s", email["email_id"])
            else:
                seen.add(email["email_id"])
                raw = email
                if no_llm:
                    extraction = {"destination":"unknown","travel_dates_text":"unknown","travellers_text":"unknown","budget_text":"unknown","trip_type":"other","special_requests":"unknown","summary":"LLM extraction skipped."}
                    reply = None
                else:
                    reply = extract(email["subject"], email["body"])
                    extraction = validate_extraction(reply)
                lead = make_lead(email, extraction)
                final = client.upsert(lead)
                outcome = "success"
                log.info("lead upserted: %s (%s)", email["email_id"], final.get("lead_id"))
        except Exception as exc:
            error = str(exc)
            log.error("processing failed for %s: %s", path.name, error)
            # Keep source content for evidence where safe, including invalid input.
            try: raw = json.loads(path.read_text(encoding="utf-8"))
            except Exception: raw = None
        evidence = {"recorded_at": datetime.now(timezone.utc).isoformat(), "source_input": raw, "llm_reply": reply,
                    "final_destination_record": final, "outcome": outcome, "error": error}
        safe_id = (raw.get("email_id") if isinstance(raw, dict) else path.stem) or path.stem
        (evidence_dir / f"{safe_id}_{path.stem}.evidence.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=Path("examples")); parser.add_argument("--crm-url", default="http://127.0.0.1:8000")
    parser.add_argument("--evidence-dir", type=Path, default=Path("evidence")); parser.add_argument("--no-llm", action="store_true", help="Day 2 CRM path without calling the LLM")
    args = parser.parse_args(); run(args.input_dir, args.crm_url, args.evidence_dir, args.no_llm)
