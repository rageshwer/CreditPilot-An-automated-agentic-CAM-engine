""" This is the streamlit page where the LLM extracted fields from the profit and loss statement are presented to
the human for checking before proceeding with the normalization and sanity checks. The verified json is
stored in artifacts/verified_json/pl.json.
Run from the repository root with streamlit run frontend/review_pl.py."""

#==============================================================================================================
# Importing libraries
#==============================================================================================================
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
from llm_extraction.pl_schema import PlStatementContext, ProfitLossPeriodRaw

RAW = ROOT / "artifacts/extracted_json/pl.json"
OUT = ROOT / "artifacts/verified_json/pl.json"
OUT.parent.mkdir(parents=True, exist_ok=True)
MD = ROOT / "artifacts/parsed_md/pl.md"
PDF = ROOT / "data/pl.pdf"

#===============================================================================================================================
# Helper methods
#===============================================================================================================================
def clean(value):
    """Save empty cells as JSON null and preserve all other amounts as strings."""
    return None if pd.isna(value) or not str(value).strip() else str(value)


def show_source():
    '''This method displays the original scanned pdf, markdown and llm extracted json to reviewer.'''
    if PDF.exists():
        with st.expander("Original PDF", expanded=True):
            st.download_button("Download PDF", PDF.read_bytes(), "pl.pdf", "application/pdf")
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

st.set_page_config(page_title="CreditPilot · Profit and loss", layout="wide")
st.caption("CREDITPILOT   /   FINANCIAL STATEMENTS")
st.title("Profit and loss review")

#==============================================================================================================
# Reading the LLM extraction and parsed Markdown
#==============================================================================================================
try:
    original = RAW.read_bytes()
    raw = PlStatementContext.model_validate_json(original)
    markdown = MD.read_text(encoding="utf-8") if MD.exists() else ""
except (OSError, ValidationError) as exc:
    st.error(f"Unable to load the extraction. {exc}")
    st.stop()


# A changed input must not inherit edits from another extraction.

digest = hashlib.sha256(original + markdown.encode()).hexdigest()
saved = OUT.read_bytes() if OUT.exists() else None
if st.session_state.get("approved") == (digest, saved) and saved:
    st.success(f"Approved profit and loss statement saved to {OUT.relative_to(ROOT)}")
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

#==============================================================================================================
# Preparing the reporting periods and financial fields
#==============================================================================================================
labels = [p.period_label for p in raw.periods]
fields = [k for k in ProfitLossPeriodRaw.model_fields if k not in ("period_label", "additional_lines")]
names = {k: k.replace("_", " ").capitalize() for k in fields}
candidate = raw.model_dump()
periods = candidate.pop("periods")

#==============================================================================================================
# Displaying the original document and the editable profit and loss statement side by side
#==============================================================================================================
left, right = st.columns([4, 6], gap="large")
with left:
    show_source()
with right:

    #==============================================================================================================
    # Editing company details and reporting dates
    #==============================================================================================================
    with st.expander("Statement details and dates", expanded=False):
        # Use dropdowns for fields with fixed choices in the Pydantic schema.
        properties = PlStatementContext.model_json_schema()["properties"]
        a, b = st.columns(2)
        for i, (key, value) in enumerate(candidate.items()):
            title = key.replace("_", " ").capitalize()
            options = properties[key]["anyOf"][0].get("enum")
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


    #==============================================================================================================
    # Displaying one row per financial field and one column per reporting period
    #==============================================================================================================
    st.subheader("Reported amounts")
    data = {"Field": list(names.values())}
    for label, period in zip(labels, periods):
        data[label] = [period[key] for key in fields]

    grid = pd.DataFrame(data, dtype="string")
    edited = st.data_editor(
        grid, hide_index=True, disabled=["Field"], height=520,
        column_config={"Field": st.column_config.TextColumn(width=230)},
        key=digest+"amounts",
    )

    #==============================================================================================================
    # Copying the corrected amounts back into each period
    #==============================================================================================================
    for label, period in zip(labels, periods):
        for key, value in zip(fields, edited[label]):
            period[key] = clean(value)


    #==============================================================================================================
    # Showing unmapped amounts for reference only
    #==============================================================================================================
    st.subheader("Unmapped amounts")
    st.caption("Copy any relevant amount into the table above. These rows stay in the original extraction only.")
    for label, period in zip(labels, periods):
        lines = period.pop("additional_lines")
        if lines:
            with st.expander(f"{label} · {len(lines)} rows"):
                st.dataframe(lines, hide_index=True)

#==============================================================================================================
# Putting the edited periods back into the statement
#==============================================================================================================
st.divider()
candidate["periods"] = periods
try:
    approved = PlStatementContext.model_validate(candidate)
except ValidationError as exc:
    st.error(f"Check the statement details and dates. {exc}")
    st.stop()

# Pydantic adds the default empty additional_lines list back during validation.
# Exclude that key from every period when writing the verified JSON.
payload = approved.model_dump_json(
    indent=4, exclude={"periods": {"__all__": {"additional_lines"}}}
).encode()


#==============================================================================================================
# Saving the verified JSON without modifying the original extraction
#==============================================================================================================
version = hashlib.sha256(payload + (saved or b"") + digest.encode()).hexdigest()
replace = saved is None or st.checkbox("Replace the existing verified file.", key=version+"replace")
if st.button("Approve and save", type="primary", disabled=not replace):
    try:
        if (RAW.read_bytes() != original or (OUT.read_bytes() if OUT.exists() else None) != saved
                or (MD.read_text(encoding="utf-8") if MD.exists() else "") != markdown):
            st.error("The files changed during review. Reload before saving.")
            st.stop()
        # Finish writing the temporary file before replacing the previous verified copy.
        with NamedTemporaryFile(dir=OUT.parent, delete=False) as tmp:
            tmp.write(payload)
        Path(tmp.name).replace(OUT)
        st.session_state.approved = (digest, payload)
        st.rerun()
    except OSError as exc:
        st.error(f"Could not save the approved file. {exc}")
