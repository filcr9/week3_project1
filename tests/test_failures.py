import json
from pathlib import Path
import pytest
from src.contracts import ContractError, validate_input, validate_extraction, LLM_FIELDS
from src.pipeline import run
from src.normalization import make_lead

VALID = {"email_id":"mail-x","received_at":"2026-04-02T10:30:00+01:00","sender_email":"x@example.test","subject":"Lisbon 12-15 June 2026","body":"Two travellers, budget €900."}
GOOD = {"destination":"Lisbon","travel_dates_text":"12-15 June 2026","travellers_text":"Two travellers","budget_text":"€900","trip_type":"city","special_requests":"none","summary":"A Lisbon city trip for two travellers."}

# 1. Missing required input field

def test_missing_required_input_field():
    bad = dict(VALID); del bad["body"]
    with pytest.raises(ContractError, match="missing required input field"):
        validate_input(bad)

# 2. Invalid input type

def test_invalid_input_type():
    bad = dict(VALID, sender_email=17)
    with pytest.raises(ContractError, match="invalid input type"):
        validate_input(bad)

def test_invalid_input_is_rejected_before_destination_client(tmp_path, monkeypatch):
    from src import pipeline
    source = tmp_path / "input"; source.mkdir()
    bad = dict(VALID); del bad["body"]
    (source / "bad.json").write_text(json.dumps(bad))
    def forbidden_client(*args, **kwargs):
        raise AssertionError("destination client must not be constructed for invalid-only input")
    monkeypatch.setattr(pipeline, "CRMClient", forbidden_client)
    evidence = tmp_path / "evidence"
    run(source, "http://unused", evidence)
    result = json.loads(next(evidence.glob("*.json")).read_text())
    assert result["outcome"] == "rejected"
    assert result["source_input"] == bad

# 3. LLM reply is not valid JSON

def test_llm_invalid_json():
    with pytest.raises(ContractError, match="not valid JSON"):
        validate_extraction('{"destination":')

# 4. LLM response missing required field

def test_llm_missing_required_field():
    bad = {k:v for k,v in GOOD.items() if k != "destination"}
    with pytest.raises(ContractError, match="missing required field"):
        validate_extraction(bad)

# 5. Destination API failure: error is recorded, no success record is claimed

def test_destination_api_failure_records_failure(tmp_path, monkeypatch):
    from src import pipeline
    monkeypatch.setattr(pipeline, "extract", lambda subject, body: json.dumps(GOOD))
    class BrokenCRM:
        def __init__(self, *args, **kwargs): pass
        def upsert(self, lead): raise RuntimeError("CRM 503")
    monkeypatch.setattr(pipeline, "CRMClient", BrokenCRM)
    source = tmp_path / "input"; source.mkdir()
    (source / "one.json").write_text(json.dumps(VALID))
    evidence = tmp_path / "evidence"
    run(source, "http://unused", evidence)
    result = json.loads(next(evidence.glob("*.json")).read_text())
    assert result["outcome"] == "rejected"
    assert result["final_destination_record"] is None
    assert result["error"] == "CRM 503"

# 6. Duplicate source record is skipped; only first is sent

def test_duplicate_source_record_blocked(tmp_path, monkeypatch):
    from src import pipeline
    monkeypatch.setattr(pipeline, "extract", lambda subject, body: json.dumps(GOOD))
    class CountingCRM:
        calls = 0
        def __init__(self, *args, **kwargs): pass
        def upsert(self, lead):
            self.calls += 1
            return {"lead_id": lead["email_id"], **lead}
    crm = CountingCRM()
    monkeypatch.setattr(pipeline, "CRMClient", lambda *a, **k: crm)
    source = tmp_path / "input"; source.mkdir()
    (source / "a.json").write_text(json.dumps(VALID))
    (source / "b.json").write_text(json.dumps(VALID))
    evidence = tmp_path / "evidence"
    run(source, "http://unused", evidence)
    results = [json.loads(p.read_text()) for p in evidence.glob("*.json")]
    assert crm.calls == 1
    assert sorted(x["outcome"] for x in results) == ["duplicate", "success"]
    duplicate = next(x for x in results if x["outcome"] == "duplicate")
    assert duplicate["source_input"]["email_id"] == VALID["email_id"]

def test_invalid_extraction_never_reaches_destination():
    bad = dict(GOOD, travel_dates_text="in July")
    extraction = validate_extraction(bad)
    with pytest.raises(ContractError, match="verbatim"):
        make_lead(VALID, extraction)
