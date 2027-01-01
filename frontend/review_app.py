import json
from decimal import Decimal

import pandas as pd
import pymupdf
import streamlit as st

from verification import ARTIFACTS, ROOT, SCALES, SECTIONS, amount, label, parse_date, verify, save
SOURCE_PATH = ROOT / 'artifacts' / 'data'

def display_amount(raw):
    value = amount(raw)
    if value is not None and Decimal(str(float(value))) != value:
        raise ValueError("Amount exceeds numeric precision.")
    return value


def review(kind):
    path = ARTIFACTS / "extracted_json" / f"{kind}.json"
    if not path.exists():
        st.warning(f"Missing {path.name}")
        return
    statement = json.loads(path.read_text(encoding="utf-8"))
    periods = statement["periods"]
    source, editor = st.columns([4, 6])
    with source:
        pdf = SOURCE_PATH / f"{kind}.pdf"
        if pdf.exists():
            with pymupdf.open(pdf) as doc:
                page = st.number_input("Page", 1, len(doc), key=f"{kind}_page")
                st.image(doc[page - 1].get_pixmap(dpi=144).tobytes("png"), width="stretch")

    with editor:
        statement["entity_name"] = st.text_input("Entity", statement.get("entity_name") or "", key=kind+"_name")
        left, right = st.columns(2)
        statement["currency"] = left.text_input("Currency", statement.get("currency") or "", key=kind+"_currency").strip().upper() or None
        if kind == "bs":
            statement["business_type"] = st.selectbox(
                "Nature of Business",
                [
                    "MANUFACTURING",
                    "TRADING",
                    "SERVICES",
                    "CONSTRUCTION",
                    "REAL_ESTATE",
                    "MIXED",
                    "OTHER",
                ],
                index=None,
            )
        units = list(SCALES)
        unit = statement.get("unit")
        statement["unit"] = right.selectbox("Source unit", units,
            index=units.index(unit) if unit in units else None, key=kind+"_unit")

        dates = [col.date_input(period["period_label"], parse_date(period["period_label"]),
                                min_value="1900-01-01", max_value="2100-12-31", key=f"{kind}_date{i}")
                 for i, (col, period) in enumerate(zip(st.columns(len(periods)), periods))]
        st.caption("Enter source amounts. Totals are calculated. EPS stays unscaled. Unmapped rows are excluded.")
        with st.expander("Original extraction"):
            st.json(periods, expanded=False)

        tables = []
        cell_errors = []
        slots = {}
        with st.container(height=680):
            for section in SECTIONS[kind]:
                with st.expander(section.label, expanded=True):
                    if section.hint:
                        st.caption(section.hint)
                    for parent, fields in section.children.items():
                        st.markdown(f"**{label(parent)}**")
                        table = {"Field": [label(key) for key in fields]}
                        config = {}
                        corrections = []
                        for i, period in enumerate(periods, 1):
                            column = f"{i} · {period['period_label']}"
                            numbers = []
                            places = 2
                            for key in fields:
                                raw = period.get(key)
                                try:
                                    value = display_amount(raw)
                                except ValueError:
                                    if key not in corrections:
                                        corrections.append(key)
                                    value = None
                                if value is not None:
                                    places = max(places, -value.as_tuple().exponent)
                                numbers.append(float(value) if value is not None else None)
                            table[column] = pd.array(numbers, dtype="float64")
                            config[column] = st.column_config.NumberColumn(format=f"%.{places}f")
                        frame = pd.DataFrame(table, index=fields).drop(index=corrections)
                        if not frame.empty:
                            edited = st.data_editor(
                                frame, disabled=["Field"], column_config=config,
                                hide_index=True, width="stretch", height="content",
                                key=f"{kind}_{parent}",
                            )
                            tables.append(edited.drop(columns="Field"))

                        # Numeric grid columns cannot display malformed source text.
                        for key in corrections:
                            row = {}
                            cells = st.columns([2] + [1] * len(periods), vertical_alignment="bottom")
                            cells[0].write(label(key))
                            for i, column in enumerate(config):
                                raw = periods[i].get(key)
                                token = f"correct_{kind}_{key}_{i}"
                                try:
                                    value = display_amount(raw)
                                    text = "" if value is None else f"{value:.{max(2, -value.as_tuple().exponent)}f}"
                                except ValueError:
                                    text = str(raw)
                                entry = cells[i+1].text_input(column, text, key=token)
                                row[column] = entry
                                try:
                                    value = display_amount(entry)
                                    if value is None and text:
                                        raise ValueError("Enter a corrected amount or zero.")
                                except ValueError as exc:
                                    cell_errors.append(f"{column} · {label(key)} · {exc}")
                                    st.html(f"""<style>.st-key-{token} input {{
                                        background-color:#fee2e2!important;color:#991b1b!important;
                                        box-shadow:inset 0 0 0 2px #dc2626;
                                    }}</style>""")
                            tables.append(pd.DataFrame([row], index=[key]))
                    if section.totals:
                        slots[section.label] = st.empty()
        edits = pd.concat(tables).astype(object)
        try:
            errors, totals, result = verify(kind, statement, dates, edits)
        except ValueError as error:
            st.error(str(error))
            return
        errors.extend(message for message in cell_errors if message not in errors)
        if totals:
            calculated = pd.DataFrame(totals)
            for section in SECTIONS[kind]:
                if section.totals:
                    keys = [key for key, _ in section.totals]
                    rows = calculated.loc[keys].rename(index=label)
                    slots[section.label].dataframe(rows, width="stretch", height="content")
        for error in errors:
            st.error(error)
        if not errors:
            st.success("All checks passed")
        if st.button("Approve and save", key=kind+"_save", type="primary", disabled=bool(errors)):
            try:
                save(kind, result)
            except ValueError as error:
                st.error(str(error))
                return
            st.success(f"Saved verified_json/{kind}.json")


st.set_page_config(page_title="Review statements", layout="wide")
st.title("Review statements")
titles = {"bs": "Balance sheet", "pl": "Profit and loss", "cf": "Cash flow"}
for tab, kind in zip(st.tabs(list(titles.values())), titles):
    with tab:
        review(kind)
