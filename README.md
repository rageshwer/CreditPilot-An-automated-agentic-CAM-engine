# CreditPilot

CreditPilot helps credit officers review MSME balance sheets (BS), profit and loss statements (PL) and cash flows (CF) across multiple periods.

## Run the workflow

From the project root, use Python 3.12. Run `python -m pip install -r requirements.txt python-dotenv` and set `GROQ_API_KEY` in `.env`. Run each Streamlit page separately.

1. **Upload** — `streamlit run frontend/get_docs.py` replaces `bs.pdf`, `pl.pdf` and `cf.pdf` in `data/` as you upload them.
2. **Parse** — `python parsing/parsing.py` uses Docling to save Markdown in `artifacts/parsed_md/`. Create that folder first if missing.
3. **Extract** — `python llm_extraction/extraction.py` sends Markdown to Groq. Pydantic validates the raw strings, metadata and unmapped rows saved in `artifacts/extracted_json/`.
4. **Review and approve** — Verify the entity, dates, currency, scale and prefilled amounts against the PDF. Add unmapped amounts to the right field or its section’s Other row.

| Review page | Mandatory checks |
|---|---|
| `streamlit run frontend/review_bs.py` | Assets and funding are present. Assets equal equity plus liabilities. |
| `streamlit run frontend/review_pl.py` | Income and costs are present. Returns, stock and expense signs follow the entry rules. |
| `streamlit run frontend/review_cf.py` | Use one operating method. Opening cash plus net movements and exchange effects equals closing cash components. |

All pages flag overlapping entries and calculate read-only totals from components. BS and CF allow a rounding difference of 0.02 in the original scale. Invalid amounts appear in red. Saving stays locked until every period passes. Reviewers check completeness and classification.

## Approved data

Approval saves numeric JSON in `artifacts/verified_json/` with ISO dates, currency and source scale. Amounts are converted to currency units. EPS stays per share. Unmapped rows remain in the raw extraction.

## Add a field

In the relevant `llm_extraction/*_schema.py` period model, specify an existing parent. For example, in BS, add

```python
deferred_income: str | None = Field(
    default=None, description="Deferred income",
    json_schema_extra={"parent": "non_current_liabilities"},
)
```

The field automatically appears in review, contributes to its parent sum and is saved on approval. New parent groups, special formulas and mandatory checks belong in `frontend/review_rules.py`.

Run tests with `python -m unittest discover -s tests`.

## Planned work

SQL storage, financial ratios, cross-statement checks, anomaly detection, stress testing, policy review and AI-assisted Credit Appraisal Memorandum (CAM) generation.
