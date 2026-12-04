"""
This script takes input the balance sheet pdf and produces 2 artifacts : df of balance sheet and full file .md for LLM to find the 
context of the BS like currency and unit in another script.
"""
#=================================================================================================================================
# Importing libraries
#=================================================================================================================================
import warnings
warnings.filterwarnings('ignore')
import pandas as pd
from pathlib import Path
from parsing_helper import converter,convert_to_df_md

#=================================================================================================================================
# Setting up paths
#=================================================================================================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent

pdf_path = PROJECT_ROOT / "data" / "bs.pdf"
csv_path = PROJECT_ROOT / "artifacts" / "parsed_dataframes" / "bs.csv"
md_path = PROJECT_ROOT / "artifacts" / "parsed_md" / "bs.md"
#=================================================================================================================================
# Loading, converting and saving the csv and md
#=================================================================================================================================
df,markdown = convert_to_df_md(pdf_path)

# Saving into specified paths:
try:
    df.to_csv(csv_path)
except:
    print("DF not generated!")

Path(md_path).write_text(markdown,encoding='utf-8')