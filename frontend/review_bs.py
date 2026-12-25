""" This is the streamlit page where the LLM extracted fields from the balance sheet are presented to 
the human for checking before proceeding with the normalization and sanity checks. The verified json is
stored in artifacts/verified_json/bs.json.
Run from the repository root with streamlit run frontend/review_bs.py."""
import hashlib
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
import pandas as pd
import streamlit as st
from pydantic import ValidationError

#===============================================================================================================================
# Setting up Paths
#===============================================================================================================================
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from llm_extraction.bs_schema import BsStatementContext, BalanceSheetPeriodRaw

RAW = ROOT / "artifacts/extracted_json/bs.json"

OUT = ROOT / "artifacts/verified_json/bs.json"
OUT.parent.mkdir(parents=True, exist_ok=True)
MD = ROOT / "artifacts/parsed_md/bs.md"
PDF = ROOT / "data/bs.pdf"

#===============================================================================================================================
# Helper methods
#===============================================================================================================================

def source_columns(markdown):
    """Match only exact headers and cells. This is specific to pipe tables."""
    columns = {}
    active = {}
    for line in markdown.splitlines():
        if not line.strip().startswith("|"):
            active = {}
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if any(c.lower().startswith("as at") for c in cells):
            active = {i: c for i, c in enumerate(cells) if c.lower().startswith("as at")}
        else:
            for i, label in active.items():
                if i < len(cells):
                    columns.setdefault(label, set()).add(cells[i])
    return columns


def clean(value):
    return None if pd.isna(value) or not str(value).strip() else str(value)


def show_source():
    if PDF.exists():
        with st.expander("Original PDF", expanded=True):
            st.download_button("Download PDF", PDF.read_bytes(), "bs.pdf", "application/pdf")
            try:
                import pymupdf as fitz
                with fitz.open(PDF) as doc:
                    page = st.number_input("Page", 1, len(doc), 1)
                    pix = doc[page - 1].get_pixmap(matrix=fitz.Matrix(2, 2))
                    st.image(pix.tobytes("png"), width="stretch")
            except (ImportError, RuntimeError, ValueError, OSError) as exc:
                st.warning(f"Preview unavailable. Download the PDF to compare. {exc}")
    with st.expander("Parsed Markdown", expanded=not PDF.exists()):
        st.markdown(markdown)
    with st.expander("Original extraction"):
        st.json(raw.model_dump(), expanded=False)

#===============================================================================================================================
# Setting up streamlit page
#===============================================================================================================================

st.set_page_config(page_title="CreditPilot · Balance sheet", layout="wide")
st.caption("CREDITPILOT   /   FINANCIAL STATEMENTS")
st.title("Balance sheet review")
try:
    original = RAW.read_bytes()
    raw = BsStatementContext.model_validate_json(original)
    markdown = MD.read_text(encoding="utf-8") if MD.exists() else ""
except (OSError, ValidationError) as exc:
    st.error(f"Unable to load the extraction. {exc}")
    st.stop()


# A changed input must not inherit edits from another extraction.

digest = hashlib.sha256(original + markdown.encode()).hexdigest()
saved = OUT.read_bytes() if OUT.exists() else None
if st.session_state.get("approved") == (digest, saved) and saved:
    st.success(f"Approved balance sheet saved to {OUT.relative_to(ROOT)}")
    st.download_button("Download approved JSON", saved, OUT.name, "application/json")
    if st.button("Review original again"):
        del st.session_state.approved
        st.rerun()
    st.stop()

st.subheader(raw.entity_name or "Unnamed entity")
st.caption("Compare the PDF with the extraction. Keep signs, commas and dashes. Clear a cell for missing data.")
if saved:
    st.info("A verified file already exists. This review starts from the original extraction.")
    st.download_button("Download previous verified file", saved, OUT.name, "application/json")
columns = source_columns(markdown)
labels = [p.period_label for p in raw.periods]
fields = [k for k in BalanceSheetPeriodRaw.model_fields if k not in ("period_label", "additional_lines")]
names = {k: k.replace("_", " ").capitalize() for k in fields}
candidate = raw.model_dump()
periods = candidate.pop("periods")
left, right = st.columns([4, 6], gap="large")
with left:
    show_source()
with right:
    with st.expander("Statement details and dates", expanded=True):
        a, b = st.columns(2)
        for i, (key, value) in enumerate(candidate.items()):
            title = key.replace("_", " ").capitalize()
            options = BsStatementContext.model_json_schema()["properties"][key]["anyOf"][0].get("enum")
            widget = (a, b)[i % 2]
            if options:
                choices = [None, *options]
                candidate[key] = widget.selectbox(title, choices, index=choices.index(value),
                                                  format_func=lambda x: x or "Unknown", key=digest+key)
            else:
                candidate[key] = clean(widget.text_input(title, value or "", key=digest+key))
        for i, p in enumerate(periods):
            p["period_label"] = st.text_input(f"Column {i+1} · {labels[i]}", labels[i], key=f"{digest}date{i}")
        st.caption("The grid keeps the original column headings. Edited dates apply on save.")

    def flag(i, value):
        if value is None:
            return ""
        if labels[i] not in columns:
            return "Header unavailable"
        if value in columns[labels[i]]:
            return ""
        return "Other period" if any(value in values for values in columns.values()) else "No exact match"

    st.subheader("Reported amounts")
    st.caption("Check flags compare the original strings with Markdown cells. A match cannot confirm the row classification.")
    rows = []
    for key in fields:
        amounts = [p[key] for p in periods]
        alerts = [str(i+1) for i, v in enumerate(amounts) if flag(i, v)]
        rows.append([names[key], ", ".join(alerts), *amounts])
    grid = pd.DataFrame(rows, columns=["Field", "Check column", *labels], dtype="string")
    edited = st.data_editor(grid, hide_index=True, disabled=["Field", "Check column"],
                            column_config={"Field": st.column_config.TextColumn(width=230),
                                           **{l: st.column_config.TextColumn(l) for l in labels}},
                            height=520, key=digest+"amounts")
    issues = []
    for i, p in enumerate(periods):
        for j, key in enumerate(fields):
            value = clean(edited.iloc[j, i+2])
            p[key] = value
            reason = flag(i, value)
            if reason:
                issues.append([labels[i], names[key], value, reason])
    if issues:
        st.warning(f"{len(issues)} current entries need a source check. Confirm corrections against the PDF.")
        st.dataframe(pd.DataFrame(issues, columns=["Period", "Field", "Value", "Reason"]), hide_index=True)

    st.subheader("Additional lines")
    st.caption("Copy any mapped amount into the grid above, then remove its extra row. Remove duplicates from the wrong year. " \
    "Keep genuine unmapped lines here.")
    for i, p in enumerate(periods):
        lines = p["additional_lines"]
        with st.expander(f"{labels[i]} · {len(lines)} extracted rows", expanded=bool(lines)):
            keys = ["section", "label", "raw_value", "review_reason"]
            table = pd.DataFrame(lines, columns=keys, dtype="string")
            table.insert(0, "Source check", [flag(i, row["raw_value"]) for row in lines])
            extra = st.data_editor(table, hide_index=True, num_rows="dynamic",
                                   disabled=["Source check"], key=f"{digest}extra{i}")
            p["additional_lines"] = [{k: clean(row[k]) for k in keys} for _, row in extra.iterrows()]

st.divider()
candidate["periods"] = periods
try:
    approved = BsStatementContext.model_validate(candidate)
except ValidationError as exc:
    st.error(f"Check dates and required additional line amounts. {exc}")
    st.stop()

payload = approved.model_dump_json(indent=4).encode()
version = hashlib.sha256(payload + (saved or b"") + digest.encode()).hexdigest()
confirmed = st.checkbox("I checked the periods, amounts, source warnings and additional lines against the statement.",
                        key=version+"confirm")
replace = saved is None or st.checkbox("Replace the existing verified file.", key=version+"replace")
if st.button("Approve and save", type="primary", disabled=not (confirmed and replace)):
    try:
        if (RAW.read_bytes() != original or (OUT.read_bytes() if OUT.exists() else None) != saved
                or (MD.read_text(encoding="utf-8") if MD.exists() else "") != markdown):
            st.error("The files changed during review. Reload before saving.")
            st.stop()
        with NamedTemporaryFile(dir=OUT.parent, delete=False) as tmp:
            tmp.write(payload)
        Path(tmp.name).replace(OUT)
        st.session_state.approved = (digest, payload)
        st.rerun()
    except OSError as exc:
        st.error(f"Could not save the approved file. {exc}")
