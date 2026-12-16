from __future__ import annotations

import argparse
import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from .contracts import validate_extraction, validate_input
from .crm_client import CRMClient
from .llm import extract
from .normalization import make_lead

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pipeline")


def _write_evidence(
    evidence_dir: Path,
    source_path: Path,
    source_input: Any,
    llm_reply: str | None,
    final_record: dict | None,
    outcome: str,
    error: str | None,
) -> None:
    """Write one evidence file without allowing source IDs to escape evidence_dir."""
    raw_id = source_input.get("email_id") if isinstance(source_input, dict) else None
    safe_id = re.sub(r"[^A-Za-z0-9._-]+", "_", str(raw_id or source_path.stem)).strip("._")
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", source_path.stem).strip("._") or "email"
    evidence = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "source_input": source_input,
        "llm_reply": llm_reply,
        "final_destination_record": final_record,
        "outcome": outcome,
        "error": error,
    }
    evidence_path = evidence_dir / f"{safe_id}_{safe_stem}.evidence.json"
    evidence_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")


def _read_raw(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def run(input_dir: Path, crm_url: str, evidence_dir: Path, no_llm: bool = False) -> None:
    load_dotenv()
    evidence_dir.mkdir(parents=True, exist_ok=True)

    # Validate source files before making any destination API request.
    valid_emails: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted(input_dir.glob("*.json")):
        raw = _read_raw(path)
        try:
            email = validate_input(raw)
        except Exception as exc:
            log.error("input rejected for %s: %s", path.name, exc)
            _write_evidence(evidence_dir, path, raw, None, None, "rejected", str(exc))
            continue
        valid_emails.append((path, email))

    if not valid_emails:
        return

    client = CRMClient(crm_url, os.getenv("CRM_API_TOKEN"))
    existing_ids: set[str] = set()
    crm_lookup_error: str | None = None
    try:
        if hasattr(client, "list_leads"):
            existing_ids = {row.get("email_id") for row in client.list_leads()}
    except Exception as exc:
        # Fail closed: without the CRM's current IDs, duplicate protection is unknown.
        crm_lookup_error = f"could not check existing CRM records: {exc}"
        log.error(crm_lookup_error)

    seen: set[str] = set()
    for path, email in valid_emails:
        raw = email
        reply = None
        final = None
        outcome = "rejected"
        error = None
        try:
            if crm_lookup_error:
                raise RuntimeError(crm_lookup_error)
            if email["email_id"] in seen or email["email_id"] in existing_ids:
                outcome, error = "duplicate", "duplicate source email_id"
                log.info("duplicate source skipped: %s", email["email_id"])
            else:
                seen.add(email["email_id"])
                if no_llm:
                    extraction = {
                        "destination": "unknown",
                        "travel_dates_text": "unknown",
                        "travellers_text": "unknown",
                        "budget_text": "unknown",
                        "trip_type": "other",
                        "special_requests": "unknown",
                        "summary": "LLM extraction skipped.",
                    }
                else:
                    # The LLM receives only the natural-language email fields.
                    reply = extract(email["subject"], email["body"])
                    extraction = validate_extraction(reply)
                lead = make_lead(email, extraction)
                final = client.upsert(lead)
                outcome = "success"
                log.info("lead upserted: %s (%s)", email["email_id"], final.get("lead_id"))
        except Exception as exc:
            error = str(exc)
            log.error("processing failed for %s: %s", path.name, error)
        _write_evidence(evidence_dir, path, raw, reply, final, outcome, error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=Path("examples"))
    parser.add_argument("--crm-url", default="http://127.0.0.1:8000")
    parser.add_argument("--evidence-dir", type=Path, default=Path("evidence"))
    parser.add_argument("--no-llm", action="store_true", help="Day 2 CRM path without calling the LLM")
    args = parser.parse_args()
    run(args.input_dir, args.crm_url, args.evidence_dir, args.no_llm)
