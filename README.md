# System Contracts and AI Integration

A five-day bootcamp project that turns synthetic travel inquiry emails into CRM leads. Deterministic Python validates input, normalizes dates and numbers, sets status, blocks duplicate `email_id` values, updates matching `thread_id` leads, and records evidence. The LLM has one task: extract language fields from the email subject and body.

## The problem

Travel teams receive trip requests by email. Staff often have to read each message, copy travel details into a CRM, check for duplicates, and remember which requests need follow-up. This project demonstrates how to organise that first step.

## Scope

- Synthetic JSON emails only.
- Local FastAPI mock CRM; its records are held in memory and reset when the server restarts.
- One LLM extraction call per new valid email. The model receives only `subject` and `body`.
- No agents, MCP, RAG, real customer data, or production CRM integration.

See [contracts.md](contracts.md) for field definitions and rejection rules, and [agents.md](agents.md) for the project rules.

## Setup

From the project directory, create and activate a virtual environment, then install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

For LLM mode, copy `.env.example` to `.env` and set `OPENAI_API_KEY` and `OPENAI_MODEL`. Keep `.env` private; it is ignored by Git. API access may require API billing or credits separately from a ChatGPT subscription.

## Run the local CRM

In one terminal:

```bash
uvicorn src.mock_crm:app --reload --reload-dir src --port 8000
```

The API documentation is at `http://127.0.0.1:8000/docs`.

## Day 2: CRM path without an LLM

In a second terminal, with the virtual environment active:

```bash
python -m src.pipeline --input-dir examples --crm-url http://127.0.0.1:8000 --evidence-dir evidence --no-llm
```

## Day 3: End-to-end extraction

After configuring `.env`, run:

```bash
python -m src.pipeline --input-dir examples --crm-url http://127.0.0.1:8000 --evidence-dir evidence
```

To rerun the same examples from a clean mock CRM, clear its in-memory records first:

```bash
curl -X DELETE http://127.0.0.1:8000/leads
```

The repeated `mail-001` is skipped. `mail-004` has a new email ID but the same thread ID as `mail-002`, so it updates that lead.

## Day 4: Tests and evidence

Run the failure-path and validation tests:

```bash
python -m pytest -q
```

Each processed input writes an evidence JSON file under `evidence/`, including the source input, raw model reply when one was requested, final CRM record when one was saved, outcome, and any error. Evidence files are ignored by Git.

## Repository map

- `src/`: source validation, prompt and LLM adapter, normalization, CRM client, mock API, and pipeline CLI.
- `examples/`: five synthetic travel inquiry emails.
- `tests/`: contract and failure-path tests.
- `contracts.md`: input, LLM, and destination contracts.
- `agents.md`: scope, safeguards, commands, and definition of done.
- `.env.example`: configuration variable names and placeholders only.



## End-to-end flow

```text
Email JSON
  ↓
Validate required fields
  ├─ Invalid → Reject and save failure evidence
  ↓ Valid
Check duplicate email ID and existing thread
  ↓
LLM extracts details from subject and body
  ↓
Validate the JSON and check facts against the email
  ↓
Python normalises dates and numbers, then sets lead status
  ↓
Create or update a lead in the local mock CRM
  ↓
Save input, LLM reply, CRM record, and outcome as evidence
```

## Success criteria

- Invalid emails are rejected before the LLM or CRM is called.
- The LLM receives only the email subject and body.
- The LLM response is checked before use.
- Python handles dates, numbers, lead status, duplicate emails, and thread updates.
- Invalid results are never sent to the CRM.
- The project saves evidence and passes its automated tests.

## Results

- Five synthetic email files were used in the demo.
- A repeated email ID was skipped.
- A new email in an existing thread updated that thread’s CRM lead.
- The run produced three CRM leads.
- An email missing its required body was rejected.
- The test suite passed: **8 passed**.
- Example success and failure evidence is in `examples/demo_evidence/`.
