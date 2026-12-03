"""
This script takes input the cash flow pdf and produces 2 artifacts : csv of cash flow and full file .md for LLM to find the 
context like currency and unit in another script.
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

pdf_path = PROJECT_ROOT / "data" / "cf.pdf"
csv_path = PROJECT_ROOT / "data" / "parsed_dataframes" / "cf.csv"
md_path = PROJECT_ROOT / "data" / "parsed_md" / "cf.md"
#=================================================================================================================================
# Loading, converting and saving the CF statement table and markdown
#=================================================================================================================================
df,markdown = convert_to_df_md(pdf_path)

# Saving csv and markdown
try:
    df.to_csv(csv_path)
except:
    print("DF not generated!")

Path(md_path).write_text(markdown,encoding='utf-8')