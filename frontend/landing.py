from collections import Counter
from datetime import date, datetime

import streamlit as st
from frontend.ui import go


def show(api):
    st.html("""
    <section style="background:linear-gradient(115deg,#072b35,#105652);border-radius:20px;
        padding:clamp(24px,5vw,64px);color:white;margin-bottom:10px">
      <div style="letter-spacing:3px;font-size:13px;color:#9ce4cd;font-weight:700">CREDITPILOT &nbsp; / &nbsp; MSME</div>
      <h1 style="color:white;font-size:clamp(32px,4vw,54px);line-height:1.1;max-width:710px;padding:22px 0">
        Financial statement review</h1>
      <div style="max-width:640px;font-size:18px;line-height:1.6;color:#d8f1ec">
        Review a borrower’s figures alongside the original PDFs. Correct extracted values,
        reconcile the statements and prepare verified data for a Credit Appraisal Memorandum (CAM).
      </div>
    </section>""")
    if st.button('Upload docs', type='primary', icon=':material/upload_file:'):
        go('upload')
    st.subheader('What you’ll need')
    cards = [('Balance sheet', 'Assets, equity and liabilities at each reporting date.'),
             ('Profit and loss', 'Revenue, costs, tax and earnings for each period.'),
             ('Cash flow', 'Operating, investing and financing movements and cash balances.')]
    for i, (column, (title, text)) in enumerate(zip(st.columns(3), cards), 1):
        with column.container(border=True):
            st.caption(f'0{i}   /   PDF')
            st.markdown(f'**{title}**')
            st.write(text)
    st.caption('One application per borrower · 25 MB per PDF · Use unlocked files')

    st.subheader('Resume an existing application')
    applications = api.applications()
    if not applications:
        st.caption('No saved applications yet.')
        return
    labels = {}
    for item in applications:
        uploaded = datetime.fromisoformat(item['uploaded_at'])
        parts = [item['entity_name']]
        if item['reporting_date']:
            end = date.fromisoformat(item['reporting_date'])
            parts.append(f'Reporting {end:%d %b %Y}')
        parts.extend([f'Uploaded {uploaded:%d %b %Y, %H:%M}', item['stage'].title()])
        labels[item['id']] = ' · '.join(parts)
    # Streamlit uses the displayed label to resolve a selection.
    counts = Counter(labels.values())
    for case, text in labels.items():
        if counts[text] > 1:
            labels[case] = f'{text} · {case[:8]}'
    chosen = st.selectbox('Saved applications', list(labels), format_func=labels.get, index=None,
                          placeholder='Search by company name or date')
    if st.button('Open application', disabled=chosen is None):
        go('verify', chosen)
