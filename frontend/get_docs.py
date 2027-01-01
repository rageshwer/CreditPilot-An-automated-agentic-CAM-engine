"""
This script provides a Streamlit interface for uploading three types of financial statement PDFs: Balance Sheet, Cash Flow Statement, 
and Profit and Loss Statement. Each uploaded PDF is saved to a specified directory (data/) on the server.
"""
import streamlit as st
from pathlib import Path

st.title("PDFs Uploader")

ROOT = Path(__file__).resolve().parent.parent
# Define and create the save directory
save_dir = Path(ROOT / "artifacts"/"data")
save_dir.mkdir(parents=True, exist_ok=True)
#===================================================================================================
# File uploader for Balance Sheet PDF
uploaded_bs= st.file_uploader("Choose the Balance Sheet PDF file", type=["pdf"])

if uploaded_bs is not None:
    save_path = save_dir / f'bs.pdf'
    
    # Write the file bytes to the specified path
    with open(save_path, "wb") as f:
        f.write(uploaded_bs.getbuffer())
        
    st.success(f"Saved bs.pdf to {save_path}")

#===================================================================================================
# File uploader for Cash Flow Statement PDF
uploaded_cf= st.file_uploader("Choose the Cash Flow Statement PDF file", type=["pdf"])

if uploaded_cf is not None:
    save_path = save_dir / f'cf.pdf'
    
    # Write the file bytes to the specified path
    with open(save_path, "wb") as f:
        f.write(uploaded_cf.getbuffer())
        
    st.success(f"Saved cf.pdf to {save_path}")

#===================================================================================================
# File uploader for Profit and Loss Statement PDF
uploaded_pl= st.file_uploader("Choose the Profit and Loss Statement PDF file", type=["pdf"])

if uploaded_pl is not None:
    save_path = save_dir / f'pl.pdf'
    
    # Write the file bytes to the specified path
    with open(save_path, "wb") as f:
        f.write(uploaded_pl.getbuffer())
        
    st.success(f"Saved pl.pdf to {save_path}")


