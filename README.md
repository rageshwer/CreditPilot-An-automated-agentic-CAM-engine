# CreditPilot

CreditPilot helps credit officers review MSME balance sheets (BS), profit and loss statements (PL) and cash flows (CF) across multiple reporting periods. Streamlit displays the workflow. FastAPI owns documents, processing, financial checks and storage.

## Run locally

Use Python 3.12, OpenSSL and a `GROQ_API_KEY` in the project’s `.env`. From the project root run

```bash
uv venv --python 3.12  # only if .venv does not exist
uv pip install -r requirements.txt
bash run_local.sh
```

Open **https://127.0.0.1:8501**. The launcher runs both services on loopback with a local self-signed certificate. Check the certificate fingerprint printed in the terminal if the browser reports a trust warning. The Streamlit server verifies the FastAPI certificate and sends a service token. Stop both with Ctrl+C.

## Workflow

1. Select **Upload docs** and provide three unlocked PDFs for the same borrower, up to 25 MB each. Only use documents approved for external processing.
2. Docling prepares Markdown for all three PDFs. Select **Extract BS values**, **Extract PL values** or **Extract CF values** to send only that statement to Groq. Each has its own status and retry button. **Fetch existing JSON** opens a saved result without calling Groq. Re-extraction is optional before approval.
3. Open each review. Confirm dates, currency, scale and figures against the PDF. Enter unmapped amounts in the right field or add them to Other. Approve each statement to save changes. Leaving a form discards unapproved edits.
4. **Submit** rechecks and locks all three statements. The CAM dashboard polls the backend every three seconds. Analysis, tool calls, the report and monitoring values stay pending until a worker supplies them.

| Review | Mandatory checks |
|---|---|
| BS | Assets and funding are present. Assets equal equity plus liabilities. |
| PL | Required income and expense inputs, returns and sign conventions. |
| CF | One operating method. Opening cash plus movements and FX equals closing components. |

Invalid amounts turn red. Overlapping entries and failed checks block approval. Totals are calculated from inputs. BS and CF allow a 0.02 rounding difference in source units. Reviewers remain responsible for completeness and classification.

Bookmark the verification page or use **Resume an existing application** on the landing page to search by company, latest reporting date or upload date. Applications awaiting extraction show “Company pending”. Uploading again creates a separate application.

## Data and API

PDFs go to `data/<id>/`. Each `artifacts/applications/<id>/` holds Markdown, extractions, approvals, status and `verified_json/{bs,pl,cf}.json`. Verified values use currency units and ISO dates. EPS stays per share. Older unscoped files are left untouched.

For separate deployments, run one Uvicorn worker for `backend.main:app` behind HTTPS. Set the same private `CREDITPILOT_API_KEY` on both services. Set `CREDITPILOT_API_URL` and, for a private CA, `CREDITPILOT_CA` on the Streamlit server. Start it with `python -m streamlit run frontend/app.py`. API routes are documented at `/docs`. This local setup has no officer login or per-user access controls. Keep application links private and add authentication and authorization before sharing it.

## Add a field

In the relevant `llm_extraction/*_schema.py` period model, specify an existing parent. For example, in BS, add

```python
deferred_income: str | None = Field(
    default=None, description="Deferred income",
    json_schema_extra={"parent": "non_current_liabilities"},
)
```

The field automatically appears in review, contributes to its parent sum and is saved on approval. New parent groups, special formulas and mandatory checks belong in `backend/review_rules.py`.

Run tests with `python -m unittest discover -s tests`.

## Planned work

SQL storage, ratios, cross-statement checks, stress testing, anomaly detection, policy retrieval, CAM generation, LangSmith tracing and RAGAS evaluation.
