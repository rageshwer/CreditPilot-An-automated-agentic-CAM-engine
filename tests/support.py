"""Exercise the real Streamlit form through an in-process FastAPI transport."""
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pymupdf
from streamlit.testing.v1 import AppTest

from backend.main import create_app, write
from frontend.api_client import Client


def review_page(root, kind):
    case = str(uuid4())
    base = root / 'server'
    cases = base / 'artifacts/applications'
    cases.mkdir(parents=True, exist_ok=True)
    (cases / case).symlink_to(root, target_is_directory=True)
    write(root / 'status.json', {'stage': 'review'})
    with pymupdf.open() as pdf:
        pdf.new_page()
        write(base / 'data' / case / f'{kind}.pdf', pdf.tobytes())
    client = TestClient(create_app(base, 'test'), headers={'Authorization': 'Bearer test'})
    # Render only the review page, stopping when approval navigates away.
    script = f"""import streamlit as st
from frontend.review_app import render
if st.query_params.get('page') != 'verify':
    render('{kind}', st.session_state.client, '{case}')
"""
    page = AppTest.from_string(script, default_timeout=20)
    page.session_state.client = Client(client)
    return page.run()
