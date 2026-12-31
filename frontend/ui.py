"""Navigation and page-specific guidance for the Streamlit application."""
import streamlit as st

TITLES = {'bs': 'Balance sheet', 'pl': 'Profit and loss', 'cf': 'Cash flow'}
GUIDE = {
    'home': ('How it works', [
        ('Upload', 'Choose the three PDFs for one borrower.'),
        ('Extract', 'Docling reads the tables. Select each statement to extract values or fetch its saved JSON.'),
        ('Verify', 'Compare each entry with its source and resolve failed checks.'),
        ('Submit', 'Lock the approved statements and open the CAM dashboard.')]),
    'upload': ('Document processing', [
        ('HTTPS transfer', 'The API stores each set of PDFs under a separate application ID.'),
        ('Table extraction', 'Docling applies OCR and converts each PDF to Markdown.'),
        ('Structured values', 'Groq receives only the Markdown you select for extraction. Pydantic checks the returned structure. Use only documents authorized for processing.')]),
    'verify': ('Approval workflow', [
        ('Review each column', 'Use the original PDF to correct omissions, placement and signs.'),
        ('Live checks', 'FastAPI recalculates totals and checks every reporting period.'),
        ('Approval', 'Amounts are converted to currency units and dates to ISO format. Reopen an approved form to amend it before final submission.')]),
    'dashboard': ('Reading the dashboard', [
        ('Parallel analysis', 'Stress testing and anomaly detection will publish their progress and tool calls here.'),
        ('Policy and CAM', 'The planned workflow uses both analyses and retrieved policy evidence to draft the memorandum.'),
        ('Monitoring', 'Execution metrics and asynchronous retrieval evaluations update independently. Pending means no result yet.')]),
}
RULES = {
    'bs': 'Assets must equal equity plus liabilities. Avoid counting both a total and its breakdown.',
    'pl': 'Check income, expense signs, returns and overlapping entries. EPS is never multiplied by the scale.',
    'cf': 'Use one operating method. Opening cash plus movements and FX must match closing cash components.',
}


def go(page, case=None):
    params = {'page': page}
    if case:
        params['id'] = case
    st.query_params.from_dict(params)
    st.rerun()


def sidebar(page, case):
    if page in RULES:
        title = TITLES[page]
        steps = [('Source units', 'Enter the amounts as printed. A dash means zero. Parentheses indicate a negative.'),
                 ('Unmapped rows', 'Move relevant amounts into the right field or add them to Other. Avoid duplicates.'),
                 ('Mandatory checks', RULES[page]), ('Before leaving', 'Approve to save your changes. Unapproved edits are temporary.')]
    else:
        title, steps = GUIDE[page]
    with st.sidebar:
        st.markdown('### CreditPilot')
        st.caption('MSME CREDIT REVIEW')
        if case:
            st.caption('APPLICATION')
            st.code(case, language=None)
        st.divider()
        st.subheader(title)
        for i, (heading, detail) in enumerate(steps, 1):
            st.markdown(f'**{i:02}  ·  {heading}**')
            st.caption(detail)
        st.divider()
        if page in RULES:
            if st.button('Back to verification', width='stretch'):
                go('verify', case)
        if page != 'home' and st.button('Home', width='stretch'):
            go('home', case)
        if case and page == 'home' and st.button('Resume application', width='stretch'):
            go('verify', case)
