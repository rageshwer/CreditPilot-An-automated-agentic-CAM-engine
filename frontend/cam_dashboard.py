import streamlit as st
from frontend.dashboard_components import monitoring, report
from frontend.api_client import APIError
from frontend.ui import TITLES


@st.fragment(run_every=3)
def live(api, case):
    try:
        snapshot = api.get(case, '/dashboard')
        if snapshot['stage'] == 'awaiting_workflow':
            st.info('Statements submitted. CAM agents, LangSmith and RAGAS are not connected yet.')
        left, right = st.columns([2, 1], gap='large')
        with left:
            report(api, case, snapshot)
        with right:
            monitoring(snapshot)
    except APIError as exc:
        st.warning(str(exc))


def show(api, case):
    st.caption('03   /   CREDIT APPRAISAL')
    st.title('CAM dashboard')
    with st.expander('Verified statements'):
        for col, (kind, title) in zip(st.columns(3), TITLES.items()):
            col.download_button(title, api.get(case, f'/verified/{kind}', binary=True),
                                f'{kind}.json', 'application/json')
    live(api, case)
