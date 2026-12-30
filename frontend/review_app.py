"""Shared credit-officer workflow for the three Streamlit entry points."""
import hashlib
from pathlib import Path

import pymupdf as fitz
import pandas as pd
import streamlit as st

from frontend.review_io import (
    CURRENCIES, SCALES, ReviewPeriod, amount, approve, load_raw, parse_date, save,
)
from frontend.review_rules import SECTIONS, TOLERANCE, evaluate, label

TITLES = {'bs': 'Balance sheet', 'cf': 'Cash flow', 'pl': 'Profit and loss'}


def prefill(raw):
    try:
        value = amount(raw)
        return None if value is None else format(value, 'f')
    except ValueError:
        return raw  # Keep malformed OCR visible and editable.


@st.cache_data(show_spinner=False, max_entries=12)
def page_image(data, page):
    with fitz.open(stream=data, filetype='pdf') as doc:
        return doc[page].get_pixmap(matrix=fitz.Matrix(1.8, 1.8)).tobytes('png')


def references(root, kind, raw, token):
    pdf, extra = st.tabs(['Source PDF', 'Unmapped rows'])
    with pdf:
        path = root / 'data' / f'{kind}.pdf'
        try:
            data = path.read_bytes()
            with fitz.open(stream=data, filetype='pdf') as doc:
                count = len(doc)
            index = st.number_input('Page', 1, count, key=token+'page') if count > 1 else 1
            st.image(page_image(data, index - 1), width='stretch')
            st.download_button('Open PDF copy', data, path.name, 'application/pdf')
        except (OSError, RuntimeError, ValueError, IndexError, fitz.FileDataError):
            st.warning('PDF preview unavailable. Use the original document for review.')
    with extra:
        st.caption('Check the PDF column. Type each relevant amount into its field or add it to Other. '
                   'Skip duplicates. Only the entry table is saved.')
        for period in raw.periods:
            st.markdown(f'**{period.period_label}**')
            if period.additional_lines:
                rows = [{'Label': line.label, 'Amount': line.raw_value, 'Section': line.section,
                         'Reason': line.review_reason} for line in period.additional_lines]
                st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')
            else:
                st.caption('No additional rows')
    with st.expander('Original extraction'):
        st.json(raw.model_dump(), expanded=False)


def metadata(raw, token, errors):
    left, middle, right = st.columns([3, 1, 2])
    name = left.text_input('Entity', raw.entity_name or '', key=token+'name').strip()
    currency = middle.text_input('Currency · ISO code', raw.currency or '', key=token+'currency').strip().upper()
    choices = list(SCALES)
    scale = right.selectbox('Source scale', choices, index=choices.index(raw.unit) if raw.unit else None,
                            format_func=lambda k: f'{k.title()}  × {SCALES[k]:,}', key=token+'scale')
    if not name:
        errors.append('Enter the entity name.')
    if currency not in CURRENCIES:
        errors.append('Enter a valid three-letter currency code, for example INR.')
    if not scale:
        errors.append('Select the statement scale.')
    dates = []
    cols = st.columns(min(4, len(raw.periods)))
    for i, period in enumerate(raw.periods):
        dates.append(cols[i % len(cols)].date_input(
            f'Column {i+1} · {period.period_label}', value=parse_date(period.period_label),
            format='DD-MM-YYYY', min_value='1900-01-01', max_value='2100-12-31', key=f'{token}date{i}'))
    if None in dates or len(set(dates)) != len(dates):
        errors.append('Select a distinct reporting date for each column.')
    return name, currency, scale, dates


def entry_grid(kind, raw, token, headings):
    entries = [{} for _ in raw.periods]
    errors = [[] for _ in raw.periods]
    invalid_keys = [set() for _ in raw.periods]
    outputs = []
    st.caption('Enter amounts at source scale. Add unfamiliar items to the appropriate Other row. Parentheses and leading minus signs indicate negatives. '
               'A lone dash means zero. Clear missing values. Totals are read-only.')
    if kind == 'cf':
        st.info('Use signed movements. Outflows are negative. Enter either the direct or indirect operating method.')
    if kind == 'pl':
        st.info('Enter expenses as positive charges and credits as negatives. EPS stays in per-share units.')
    for section in SECTIONS[kind]:
        with st.expander(section.label, expanded=True):
            if section.hint:
                st.caption(section.hint)
            # Streamlit's data editor only supports styling read-only cells.
            # Stable widget keys let each editable amount show its own error.
            widths = [2, *([1] * len(headings))]
            header = st.columns(widths, gap='small')
            header[0].markdown('**Field**')
            for col, heading in zip(header[1:], headings):
                col.markdown(f'**{heading}**')
            for key in section.keys:
                columns = st.columns(widths, gap='small', vertical_alignment='center')
                columns[0].write(label(key))
                for i, (heading, period) in enumerate(zip(headings, raw.periods)):
                    widget = f'amount_{token}_{i}_{key}'
                    cell = columns[i+1].text_input(
                        f'{label(key)} · {heading}', value=prefill(getattr(period, key, None)) or '',
                        label_visibility='collapsed', key=widget, autocomplete='off')
                    try:
                        entries[i][key] = amount(cell)
                    except ValueError as exc:
                        invalid_keys[i].add(key)
                        errors[i].append(f'{heading} · {section.label} → {label(key)} · {exc}')
                        st.html(f"""<style>
                            .st-key-{widget} input {{
                                background-color: #ffe4e6 !important;
                                color: #881337 !important;
                                box-shadow: inset 0 0 0 2px #dc2626;
                                border-radius: 6px;
                            }}
                        </style>""")
                        st.error(errors[i][-1])
            if section.totals:
                outputs.append((section, st.empty()))
    evaluated = [evaluate(kind, row) for row in entries]
    for section, area in outputs:
        data = {'🔒 Calculated': [label(key) for key, _ in section.totals]}
        for heading, result, blocked in zip(headings, evaluated, invalid_keys):
            data[heading] = []
            for key, formula in section.totals:
                terms = formula.replace('*', section.fields).split()
                if any(term.lstrip('-') in blocked for term in terms):
                    blocked.add(key)
                    data[heading].append('🔴 Invalid component')
                    continue
                text = format(result[0][key], ',f')
                if not blocked and key in {'total_assets', 'total_equity_and_liabilities',
                                       'closing_cash_and_cash_equivalents', 'total_cash_and_cash_equivalents'}:
                    text = ('🔴 ' if any(result[1].values()) else '🟢 ') + text
                data[heading].append(text)
        area.dataframe(pd.DataFrame(data), hide_index=True, width='stretch', height='content',
                       column_config={'🔒 Calculated': st.column_config.TextColumn(width=255)})
    return entries, errors, [None if issues else result for issues, result in zip(errors, evaluated)]


def checks_panel(area, headings, evaluated, invalid):
    problems = False
    with area.container():
        st.subheader('Mandatory checks')
        if any(result is None for result in evaluated):
            for messages in invalid:
                for message in messages:
                    st.error(message)
            problems = True
        names = dict.fromkeys(name for result in evaluated if result for name in result[1])
        if names:
            data = {'Check': list(names)}
            for heading, result in zip(headings, evaluated):
                statuses = []
                for name in names:
                    if not result:
                        statuses.append('🔴 Invalid input')
                    elif name not in result[1]:
                        statuses.append('—')
                    elif result[1][name]:
                        statuses.append('🔴 ' + result[1][name])
                        problems = True
                    else:
                        statuses.append('🟢 Pass')
                data[heading] = statuses
            st.dataframe(pd.DataFrame(data), hide_index=True, height='content', width='stretch')
        for heading, result in zip(headings, evaluated):
            if result:
                failures = [f'{key} · {msg}' for key, msg in result[1].items() if msg]
                if failures:
                    st.error(heading + ' — ' + ' • '.join(failures))
    return problems


def render(kind, root: Path):
    title = TITLES[kind]
    st.set_page_config(page_title=f'CreditPilot · {title}', layout='wide')
    st.caption('CREDITPILOT  /  FINANCIAL REVIEW')
    st.title(title)
    try:
        original, raw = load_raw(root, kind)
        path = root / 'artifacts' / 'verified_json' / f'{kind}.json'
        previous = path.read_bytes() if path.exists() else None
    except (ValueError, OSError) as exc:
        st.error(f'Unable to read statement files. {exc}')
        return

    token = kind + hashlib.sha256(original).hexdigest()
    if previous and st.session_state.get(token+'saved') == previous:
        st.success(f'Saved {path.relative_to(root)} in currency units.')
        st.download_button('Download verified JSON', previous, path.name, 'application/json')
        if st.button('Start another review'):
            del st.session_state[token+'saved']
            st.rerun()
        return
    errors = []
    name, currency, scale, dates = metadata(raw, token, errors)
    headings = [f'{i+1} · {d:%d-%m-%Y}' if d else f'Column {i+1}' for i, d in enumerate(dates)]
    if errors:
        st.error(' '.join(errors))
    if kind != 'pl':
        st.caption(f'Fixed reconciliation tolerance ±{TOLERANCE} in source units.')
    panel = st.empty()
    source, table = st.columns([4, 6], gap='medium')
    with source, st.container(height=760):
        references(root, kind, raw, token)
    with table, st.container(height=760):
        entries, invalid, evaluated = entry_grid(kind, raw, token, headings)
    failed = checks_panel(panel, headings, evaluated, invalid)
    periods = []
    if not errors and not failed and not any(invalid):
        try:
            periods = [ReviewPeriod(date=d, entries=row) for d, row in zip(dates, entries)]
            approve(kind, raw, name, currency, scale, periods)
        except ValueError as exc:
            st.error(str(exc))
            failed = True

    if previous is not None:
        st.warning('A verified file exists. This page starts from the extraction. Saving will replace that file.')
        st.download_button('Download existing file', previous, path.name, 'application/json')
    disabled = bool(errors or failed or any(invalid))
    if disabled:
        st.caption('Saving is locked until every column and all statement details pass.')
    else:
        st.success(f'All checks passed. Save in {currency} units at ×{SCALES[scale]:,}. Unmapped rows are excluded.')
    button = 'Approve and replace verified JSON' if previous is not None else 'Approve and save'
    if st.button(button, type='primary', disabled=disabled) and not disabled:
        try:
            payload = save(root, kind, original, previous, name, currency, scale, periods)
            st.session_state[token+'saved'] = payload
            st.rerun()
        except (ValueError, OSError) as exc:
            st.error(f'Could not save. {exc}')
