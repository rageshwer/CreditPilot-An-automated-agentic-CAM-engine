"""Independent extraction and reuse controls for each statement."""
import streamlit as st

from frontend.ui import TITLES, go
from frontend.api_client import APIError

ACTIVE = ('queued', 'running')


@st.fragment(run_every=2)
def watch(api, case, initial):
    try:
        if api.get(case) != initial:
            st.rerun()
    except APIError as exc:
        st.warning(str(exc))


def statement(api, case, kind, title, job, approved):
    st.markdown(f'### {title}')
    if job['markdown']:
        st.download_button('Download Markdown', api.get(case, f'/markdown/{kind}', binary=True),
                           file_name=f'{kind}.md', mime='text/markdown', key='md_'+kind, on_click='ignore')
    if job['stage'] in ACTIVE:
        message = 'Queued' if job['stage'] == 'queued' else 'Extracting values'
        st.status(f'{message} · {kind.upper()}', state='running')
        return
    if job['stage'] == 'failed':
        st.error(job['error'])
    if job['available']:
        st.badge('Approved' if approved else 'Saved extraction', color='green')
        if st.button('Review again' if approved else 'Fetch existing JSON', key=kind, width='stretch'):
            go(kind, case)
        if approved:
            return
        with st.expander('Extract again'):
            st.caption('A successful new extraction replaces this JSON. A failed attempt keeps it.')
            replace = st.button(f'Re-extract {kind.upper()}', key='replace_'+kind)
        if replace:
            api.post(case, f'/extractions/{kind}?replace=true')
            st.rerun()
    else:
        action = 'Retry' if job['stage'] == 'failed' else 'Extract'
        if st.button(f'{action} {kind.upper()} values', key='extract_'+kind,
                     disabled=not job['markdown'], type='primary', width='stretch'):
            api.post(case, f'/extractions/{kind}')
            st.rerun()


def show(api, case):
    state = api.get(case)
    if state['stage'] == 'submitted':
        go('dashboard', case)
    st.caption('02   /   EXTRACTION AND REVIEW')
    st.title('Extract and verify statements')
    if state['stage'] == 'failed':
        st.error(state['error'])
        if st.button('Retry Markdown conversion'):
            api.post(case, '/retry')
            st.rerun()
        return
    if state['stage'] != 'review':
        st.status('Preparing Markdown for all three statements…', state='running')
        st.caption('No model calls yet. Bookmark this page to resume later.')
        watch(api, case, state)
        return
    ready = set(state['approved'])
    st.progress(len(ready)/3, text=f'{len(ready)} of 3 statements approved')
    st.caption('Extract sends only the selected Markdown to Groq. Fetch opens the saved review without a model call.')
    for col, (kind, title) in zip(st.columns(3), TITLES.items()):
        with col.container(border=True):
            statement(api, case, kind, title, state['statements'][kind], kind in ready)
    st.caption('Submit locks all three statements and opens the CAM dashboard.')
    if st.button('Submit', type='primary', disabled=ready != set(TITLES)):
        api.post(case, '/submit')
        go('dashboard', case)
    if any(job['stage'] in ACTIVE for job in state['statements'].values()):
        watch(api, case, state)
