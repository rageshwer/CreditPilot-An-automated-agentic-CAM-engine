import streamlit as st
from frontend.ui import TITLES, go


def show(api):
    st.caption('01   /   DOCUMENTS')
    st.title('Upload financial statements')
    st.write('Choose the three PDFs for the same borrower. Each upload starts a separate application.')
    files = {}
    with st.form('documents'):
        for column, (kind, title) in zip(st.columns(3), TITLES.items()):
            files[kind] = column.file_uploader(title, type='pdf', max_upload_size=25)
        st.caption('Upload creates Markdown. Only a later extraction sends text to Groq. Use only documents authorized for this service.')
        start = st.form_submit_button('Upload and prepare Markdown', type='primary')
    if start:
        if not all(files.values()):
            st.error('Choose a PDF for each statement.')
            return
        with st.spinner('Uploading documents…'):
            case = api.upload({k: (k+'.pdf', f.getvalue(), 'application/pdf') for k, f in files.items()})
        go('verify', case)
