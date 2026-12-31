"""Run with python -m streamlit run frontend/app.py."""
from pathlib import Path
import sys
from uuid import UUID
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
from frontend import cam_dashboard, get_docs, landing, review_app, verification
from frontend.api_client import Client, APIError
from frontend.ui import TITLES, sidebar, go

st.set_page_config(page_title='CreditPilot', page_icon=':material/account_balance:', layout='wide')
st.html("""<style>.block-container{padding-top:3.5rem;max-width:1480px}
[data-testid="stSidebar"] {border-right:1px solid #809d9d33}
button[kind="primary"]{background:#087567;border-color:#087567;color:white}</style>""")
page = st.query_params.get('page', 'home')
case = st.query_params.get('id')
try:
    if case:
        case = str(UUID(case))
except ValueError:
    case = None
if page not in ('home', 'upload', 'verify', 'dashboard', *TITLES) or (not case and page not in ('home', 'upload')):
    page = 'home'
if page not in TITLES:
    st.session_state.pop('open_review', None)
sidebar(page, case)
try:
    if 'client' not in st.session_state:
        st.session_state.client = Client()
    api = st.session_state.client
    if page == 'home':
        landing.show(api)
    elif page == 'upload':
        get_docs.show(api)
    elif page == 'verify':
        verification.show(api, case)
    elif page == 'dashboard':
        cam_dashboard.show(api, case)
    else:
        review_app.render(page, api, case)
except APIError as exc:
    st.error(str(exc))
    if st.button('Retry'):
        st.rerun()
    if case and st.button('Check application status'):
        go('verify', case)
