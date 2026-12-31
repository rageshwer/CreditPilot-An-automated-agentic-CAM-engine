import streamlit as st


def agent(title, entry):
    state = entry['state']
    with st.container(border=True):
        if state == 'running':
            st.status(title, state='running')
        else:
            st.markdown(f'**{title}**')
            st.badge(state.title(), color={'complete': 'green', 'failed': 'red'}.get(state, 'gray'))
        for tool in entry['tools']:
            st.text(f"{tool['name']} · {tool['state']}")
        if entry.get('summary'):
            st.write(entry['summary'])


def report(api, case, snapshot):
    agents = snapshot['agents']
    st.subheader('Analysis')
    agent('Stress testing', agents['stress'])
    agent('Anomaly detection', agents['anomaly'])
    agent('Policy retrieval', agents['policy'])
    st.subheader('Credit Appraisal Memorandum')
    agent('CAM generation', agents['cam'])
    if snapshot.get('report_ready'):
        content = api.get(case, '/report', binary=True)
        st.markdown(content.decode())
        st.download_button('Download CAM', content, 'cam.md', 'text/markdown')
    elif snapshot.get('draft'):
        st.markdown(snapshot['draft'])


def monitoring(snapshot):
    st.subheader('Monitoring')
    for title, items in [('LangSmith · execution', snapshot['metrics']), ('RAGAS · retrieval quality', snapshot['ragas'])]:
        with st.container(border=True):
            st.markdown(f'**{title}**')
            for key, value in items.items():
                left, right = st.columns([3, 2])
                left.write(key.replace('_', ' ').capitalize())
                if value is None and snapshot.get('metric_states', {}).get(key) == 'running':
                    right.status('Running', state='running')
                else:
                    right.write(str(value) if value is not None else 'Pending')
    if (snapshot.get('trace_url') or '').startswith('https://'):
        st.link_button('View trace', snapshot['trace_url'])
