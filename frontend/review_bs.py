"""Run with streamlit run frontend/review_bs.py from the repository root."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from frontend.review_app import render

render('bs', ROOT)
