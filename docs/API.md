# API

FastAPI provides Swagger at `/docs` and OpenAPI JSON at `/openapi.json`. Authenticated endpoints require `Authorization: Bearer <Supabase access token>`. The API validates the token against Supabase Auth and uses the same user token for RLS-scoped database requests.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Health and non-secret configuration flags |
| GET | `/api/me` | Verified current-user profile |
| GET | `/api/sample` | Existing local demo text (not the official assignment sample) |
| POST | `/api/extract` | Extract PDF, DOCX or UTF-8 TXT text; 10 MB limit |
| POST | `/api/analyze` | Run local deterministic demo analysis or live LangGraph analysis |
| GET | `/api/contracts` | List the caller's contracts and latest review |
| GET | `/api/contracts/{contract_id}` | Get one caller-owned contract and latest analysis |
| DELETE | `/api/contracts/{contract_id}` | Delete one caller-owned contract |
| GET | `/api/analysis-status/{analysis_id}` | Read a caller-owned run's status and stage list |
| GET | `/api/playbooks` | List RLS-visible playbooks and rules |
| GET | `/api/playbooks/{playbook_id}` | Read one visible playbook and its rules |
| GET | `/api/review-queue` | List unresolved human-review findings |
| GET | `/api/dashboard/stats` | Compute counts from caller-visible database rows |
| PATCH | `/api/findings/{finding_id}/decision` | Save an accepted, rejected, escalated or pending decision |
| POST | `/api/contracts/{contract_id}/export` | Export DOCX using saved accepted decisions only |
| GET | `/api/contracts/{contract_id}/report` | Export a text review report |
| POST | `/api/export` | Local-demo-only DOCX export from the supplied demo payload |

## Analysis request

```json
{
  "name": "Vendor agreement.txt",
  "source_filename": "Vendor agreement.txt",
  "text": "Payment is due Net 30 days after a valid invoice."
}
```

The response contains the contract ID, clauses, structured findings, stage statuses, provider label and playbook version. A live response is not available until Supabase and Gemini are configured. Demo results identify the `local-rule-demo` provider and mark model stages as not run.

## Decision request

```json
{
  "decision": "accepted",
  "replacement": "Payment is due Net 30 days after a valid invoice.",
  "reviewer_comment": "Approved after checking the source clause."
}
```

For findings requiring human review, accepted and rejected decisions require a reviewer comment. Accepted non-compliant findings require replacement text. The database policy and finding ownership check prevent cross-user decision updates.

## Error behavior

- `401`: missing, invalid or expired Supabase session
- `403`: RLS or authorization denied
- `409`: invalid operation for current state, such as exporting unresolved conflicts
- `413`: file exceeds 10 MB
- `415`: unsupported file type
- `422`: invalid input, unreadable document or invalid reviewer decision
- `502`/`504`: upstream AI, auth or database service failure/timeout
- `503`: required live service configuration is unavailable
