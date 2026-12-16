# Project Guide

## Purpose
Build a five-day bootcamp project demonstrating system contracts and one tightly bounded AI integration: extract travel inquiry details from synthetic email text and create/update a CRM lead.

## Active scope
- Day 1: define contracts, repository layout, and synthetic fixtures.
- Day 2: load JSON source files, validate input, and use a local mock CRM API without an LLM.
- Day 3: call one LLM extraction task using subject and body only, validate/normalize its output, and run end to end.
- Day 4: cover the six required failure cases, logs, and evidence.
- Day 5: reserved for bootcamp wrap-up within the same scope; ask before adding features.

## System contracts
See [contracts.md](contracts.md). Deterministic code owns IDs, dates, numbers, permissions, routing, status, retries, deduplication, and thread updates. The LLM only extracts the specified language fields. Synthetic data only. No agents, MCP, or RAG. Never send invalid leads to the CRM.

## Repository map
- `src/`: pipeline, validation, LLM adapter, normalization, mock CRM, and CLI.
- `examples/`: synthetic input email JSON files.
- `tests/`: contract and failure-path tests.
- `evidence/`: runtime evidence output; generated files are local and must not contain secrets.
- `contracts.md`: input, LLM, and destination contracts.
- `README.md`: setup and day-by-day run guide.
- `requirements.txt`: runtime and test dependencies.
- `.env.example`: variable names only; copy to `.env` and add a private key locally.

## Commands
- Install: `python -m pip install -r requirements.txt`
- Start mock CRM: `uvicorn src.mock_crm:app --reload --reload-dir src --port 8000`
- Process examples: `python -m src.pipeline --input-dir examples --crm-url http://127.0.0.1:8000 --evidence-dir evidence`
- Tests: `python -m pytest -q`
- LLM mode requires `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env`; do not commit `.env`.

## Definition of done
- Input contract rejects missing fields and invalid types before any LLM/API call.
- Only subject/body are sent to the single extraction call.
- Invalid/non-JSON/incomplete LLM replies never reach the CRM.
- Dates, counts, amounts, status, retry/backoff, duplicate handling, and thread updates are deterministic.
- Six required failure cases are covered; evidence captures source input, model reply, and final destination record.
- Synthetic examples run end to end against the local mock CRM.

## Secrets
Keep API keys only in `.env`, which is ignored by git. `.env.example` contains placeholders, never credentials. Do not log or write secrets to evidence. Never use real customer data.

## File change rules
Keep changes inside this repository and within the active scope. Preserve the contracts and tests when changing behavior. Do not add services, dependencies, fields, or features without asking first. Generated evidence belongs in `evidence/` and should not be committed unless explicitly requested.

## Out of scope
Agents, MCP, RAG, real customer data, autonomous decisions, model-generated IDs/dates/numbers/permissions/routing, production CRM integration, enrichment, and features beyond this brief.

## Day 2–4 implementation notes
- Day 2 path: start `uvicorn src.mock_crm:app --reload --port 8000`, then run with `--no-llm` to exercise source validation and CRM upsert without an LLM.
- Day 3 path: configure `.env`, then omit `--no-llm`; the adapter sends subject/body only.
- Day 4 checks: `python -m pytest -q`; runtime evidence is written to the evidence directory.
