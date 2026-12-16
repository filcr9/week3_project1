# System Contracts and AI Integration

## Scope and trust boundaries

The pipeline accepts synthetic inquiry email JSON, validates it, sends only `subject` and `body` to one LLM extraction call, validates and deterministically normalizes the reply, then upserts one lead to the local mock CRM API. The evidence record keeps the source input, raw LLM reply, and final destination record. No agents, MCP, RAG, real customer data, or model-driven routing/IDs/dates/numbers are in scope.

## 1. Source input contract

One UTF-8 JSON object per file.

| Field | Type | Required | Rules |
|---|---|---:|---|
| `email_id` | string | yes | Non-empty, stable source record key |
| `received_at` | string | yes | Valid ISO-8601 datetime with timezone |
| `sender_email` | string | yes | Non-empty email-like string; never sent to the LLM |
| `subject` | string | yes | String; may be empty |
| `body` | string | yes | String; may be empty |
| `sender_name` | string | no | String or null |
| `thread_id` | string | no | String or null; same thread updates existing lead |

Valid example:

```json
{"email_id":"mail-001","received_at":"2026-04-02T10:30:00+01:00","sender_email":"alex@example.test","subject":"Lisbon weekend","body":"Two travellers, 12-15 June 2026, budget €900. A city break please.","sender_name":"Alex","thread_id":"thread-001"}
```

Invalid example (missing required `body` and invalid date type):

```json
{"email_id":"mail-bad","received_at":1730000000,"sender_email":"alex@example.test","subject":"Trip","thread_id":null}
```

Reject a file if JSON cannot be parsed; a required field is absent, null, blank where non-empty is required, or has the wrong type; `received_at` is not timezone-aware ISO-8601; or an optional field has a non-string, non-null value. Duplicate `email_id` is an idempotent duplicate and is skipped. A new `email_id` with an existing non-empty `thread_id` updates that lead.

## 2. LLM extraction contract

Input to the model is exactly the email `subject` and `body` plus the extraction instructions/schema. Never include `sender_email`, `email_id`, `received_at`, `sender_name`, or `thread_id`. The model performs language extraction only. It must not calculate/normalize dates, amounts, or traveller counts.

Return exactly one JSON object with these fields:

| Field | Type | Allowed values / rules |
|---|---|---|
| `destination` | string | Place as stated, or `unknown` |
| `travel_dates_text` | string | Exact phrase from subject/body, or `unknown` |
| `travellers_text` | string | Exact phrase from subject/body, or `unknown` |
| `budget_text` | string | Exact phrase from subject/body, or `unknown` |
| `trip_type` | string | `beach`, `city`, `adventure`, `business`, `family`, `other` |
| `special_requests` | string | Requests as stated, `none` if none stated, `unknown` if unclear |
| `summary` | string | At most two sentences; no invented facts |

Valid example:

```json
{"destination":"Lisbon","travel_dates_text":"12-15 June 2026","travellers_text":"Two travellers","budget_text":"€900","trip_type":"city","special_requests":"A quiet hotel near public transport","summary":"Two travellers want a Lisbon city break from 12-15 June 2026. Their stated budget is €900 and they request a quiet hotel near public transport."}
```

Invalid example (unparseable JSON):

```text
{ destination: Lisbon, "travel_dates_text": "next month" }
```

Reject non-JSON replies, arrays/non-object JSON, missing or extra fields, wrong field types, unsupported `trip_type`, empty required strings, summaries over two sentences, and extracted number/date phrases not found verbatim in the source subject/body. Missing details must be `unknown`; never infer them. The pipeline also rejects a normalized date or number not supported by the source text.

## 3. Destination lead contract

The mock CRM accepts one validated JSON lead per inquiry at `POST /leads` and returns the created/updated record. `PUT /leads/{lead_id}` may be used for updates. The lead fields are:

| Field | Type | Rules |
|---|---|---|
| `email_id` | string | Required source trace key |
| `thread_id` | string or null | Source thread key |
| `destination` | string | Place or `unknown` |
| `travel_dates_text` | string | Exact original phrase or `unknown` |
| `start_date`, `end_date` | string or null | ISO `YYYY-MM-DD`; deterministic parser only |
| `travellers_text`, `budget_text` | string | Exact original phrase or `unknown` |
| `travellers_count` | integer or null | Deterministically parsed, positive, source-supported |
| `budget_amount` | number or null | Deterministically parsed, non-negative, source-supported |
| `trip_type` | string | Allowed LLM enum |
| `special_requests`, `summary` | string | Validated LLM text |
| `status` | string | `Ready` or `Needs follow-up`; latter if dates, travellers, or destination is unknown/unparseable |
| `source_received_at` | string | Original timezone-aware timestamp |

Valid example:

```json
{"email_id":"mail-001","thread_id":"thread-001","destination":"Lisbon","travel_dates_text":"12-15 June 2026","start_date":"2026-06-12","end_date":"2026-06-15","travellers_text":"Two travellers","travellers_count":2,"budget_text":"€900","budget_amount":900,"trip_type":"city","special_requests":"none","summary":"Two travellers want a Lisbon city break from 12-15 June 2026.","status":"Ready","source_received_at":"2026-04-02T10:30:00+01:00"}
```

Invalid example (missing trace key, invalid status and impossible count):

```json
{"destination":"Lisbon","travellers_count":0,"status":"Done"}
```

Reject before sending if any required lead field is absent/invalid, enum is invalid, normalized values contradict the source, or status is inconsistent. Never send an invalid result to the destination. Handle authentication errors, HTTP 429, and HTTP 5xx with bounded retries and exponential backoff; surface other failures without silently creating evidence that a write succeeded.

## Traceability and evidence

Each successful or rejected processing attempt writes a JSON evidence file containing `source_input`, `llm_reply` (raw reply or null if not called), `final_destination_record` (API response or null), and `outcome`/`error`. Never store secrets. The destination lead always includes `email_id`; thread updates retain the incoming email ID for the latest inquiry while preserving a history only if explicitly represented by the mock API. Duplicate source IDs must not create another lead or overwrite the prior evidence of the original attempt.
