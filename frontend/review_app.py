"""Render the API-provided form. Financial rules and persistence live in FastAPI."""
from datetime import date

import pandas as pd
import pymupdf
import json
import streamlit as st

from frontend.ui import TITLES, go


def label(key):
    return key.replace('_', ' ').capitalize().replace('eps', 'EPS').replace('Ebitda', 'EBITDA')


def references(raw, data, token):
    pdf, extra = st.tabs(['Source PDF', 'Unmapped rows'])
    with pdf:
        with pymupdf.open(stream=data, filetype='pdf') as doc:
            count = len(doc)
            index = st.number_input('Page', 1, count, key=token+'page') if count > 1 else 1
            page = doc[index-1]
            zoom = min(1.8, 2400 / max(1, page.rect.width, page.rect.height))
            st.image(page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes('png'), width='stretch')
        st.download_button('Download source', data, 'statement.pdf', 'application/pdf')
    with extra:
        st.caption('Check the PDF column. Enter relevant amounts in the right field or add them to Other. Skip duplicates.')
        for period in raw['periods']:
            st.text(period['period_label'])
            if period['additional_lines']:
                st.dataframe(pd.DataFrame(period['additional_lines']), hide_index=True)
            else:
                st.caption('No additional rows')
    with st.expander('Original extraction'):
        st.json(raw, expanded=False)
        st.download_button("Download extracted JSON", json.dumps(raw, indent=2), "extracted.json", "application/json")


def metadata(info, token):
    form = info['form']
    left, middle, right = st.columns([3, 1, 2])
    name = left.text_input('Entity', form['name'], key=token+'name').strip()
    currency = middle.text_input('Currency · ISO code', form['currency'], key=token+'currency').strip().upper()
    choices = list(info['scales'])
    scale = right.selectbox('Source scale', choices,
                            index=choices.index(form['scale']) if form['scale'] else None,
                            format_func=lambda k: f"{k.title()}  × {info['scales'][k]:,}", key=token+'scale')
    periods = []
    headers = []
    cols = st.columns(min(4, len(form['periods'])))
    for i, period in enumerate(form['periods']):
        source = info['raw']['periods'][i]['period_label']
        value = date.fromisoformat(period['date']) if period['date'] else None
        d = cols[i % len(cols)].date_input(
            f'Column {i+1} · {source}', value=value, format='DD-MM-YYYY',
            min_value='1900-01-01', max_value='2100-12-31', key=f'{token}date{i}')
        periods.append({'date': d.isoformat() if d else None, 'entries': {}})
        headers.append(f'{i+1} · {d:%d-%m-%Y}' if d else f'Column {i+1}')
    return dict(version=form['version'], revision=form.get('revision'), name=name, currency=currency, scale=scale, periods=periods), headers


def entry_grid(info, token, headers, body):
    outputs = []
    st.caption('Use the original scale. Parentheses and leading minus signs indicate negatives. A lone dash means zero.')
    widths = [2, *([1] * len(headers))]
    for section in info['sections']:
        with st.expander(section['label'], expanded=True):
            if section['hint']:
                st.caption(section['hint'])
            header = st.columns(widths, gap='small')
            header[0].markdown('**Field**')
            for col, title in zip(header[1:], headers):
                col.markdown(f'**{title}**')
            for key in section['keys']:
                columns = st.columns(widths, gap='small', vertical_alignment='center')
                columns[0].write(label(key))
                for i, title in enumerate(headers):
                    value = info['form']['periods'][i]['entries'][key]
                    body['periods'][i]['entries'][key] = columns[i+1].text_input(
                        f'{label(key)} · {title}', value=value, label_visibility='collapsed',
                        key=f'amount_{token}_{i}_{key}', autocomplete='off')
            if section['totals']:
                outputs.append((section['totals'], st.empty()))
    return outputs


def show_results(result, headers, token, outputs):
    for error in result['errors']:
        st.error(error)
    columns = result['columns']
    for keys, slot in outputs:
        table = {'🔒 Calculated': [label(key) for key in keys]}
        for title, column in zip(headers, columns):
            table[title] = [column['totals'][k] or '🔴 Invalid component' for k in keys]
        slot.dataframe(pd.DataFrame(table), hide_index=True, width='stretch', height='content')
    names = dict.fromkeys(k for col in columns for k in col['checks'])
    table = {'Mandatory checks': list(names)}
    for i, (title, col) in enumerate(zip(headers, columns)):
        for key, msg in col['invalid'].items():
            st.html(f"""<style>.st-key-amount_{token}_{i}_{key} input {{
                background-color:#ffe4e6!important;color:#881337!important;
                box-shadow:inset 0 0 0 2px #dc2626;border-radius:6px}}</style>""")
            st.error(f'{title} · {label(key)} · {msg}')
        table[title] = []
        for check in names:
            msg = col['checks'].get(check)
            table[title].append('—' if msg is None else '🔴 Failed' if msg else '🟢 Pass')
            if msg:
                st.error(f'{title} · {check} · {msg}')
    if names:
        st.dataframe(pd.DataFrame(table), hide_index=True, height='content', width='stretch')


def render(kind, api, case):
    st.caption('02   /   HUMAN REVIEW')
    st.title(TITLES[kind])
    path = f'/reviews/{kind}'
    cache = st.session_state.get('open_review')
    if not cache or cache[:2] != (case, kind):
        cache = (case, kind, api.get(case, path), api.get(case, f'/documents/{kind}', binary=True))
        st.session_state.open_review = cache
    _, _, info, data = cache
    token = kind + case.replace('-', '') + info['form']['version']
    body, headers = metadata(info, token)
    if kind != 'pl':
        st.caption(f"Fixed reconciliation tolerance ±{info['tolerance']} in source units.")
    panel = st.empty()
    source, table = st.columns([4, 6], gap='medium')
    with source, st.container(height=760):
        references(info['raw'], data, token)
    with table, st.container(height=760):
        outputs = entry_grid(info, token, headers, body)
    result = api.post(case, path + '/validate', body)
    with panel.container():
        show_results(result, headers, token, outputs)
    if result['valid']:
        st.success(f"Checks passed. Approval stores {body['currency']} amounts in currency units. Unmapped rows are excluded.")
    else:
        st.caption('Correct the highlighted entries and failed checks to unlock approval.')
    if st.button('Approve and save', type='primary', disabled=not result['valid']) and result['valid']:
        api.post(case, path + '/approve', body)
        del st.session_state.open_review
        go('verify', case)
