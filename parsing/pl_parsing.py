"""
This script takes input the profit and loss statement pdf and produces 2 artifacts : csv and full file .md for 
LLM to find the context like currency and unit in another script.
"""
#=================================================================================================================================
# Importing libraries
#=================================================================================================================================
from pathlib import Path
from parsing_helper import converter,convert_to_df_md

#=================================================================================================================================
# Setting up paths
#=================================================================================================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent

pdf_path = PROJECT_ROOT / "data" / "pl.pdf"
csv_path = PROJECT_ROOT / "artifacts" / "parsed_dataframes" / "pl.csv"
md_path = PROJECT_ROOT / "artifacts" / "parsed_md" / "pl.md"
#=================================================================================================================================
# Loading, converting and saving the PL statement table and markdown
#=================================================================================================================================
df,markdown = convert_to_df_md(pdf_path)

# Saving csv and markdown
try:
    df.to_csv(csv_path)
except:
    print("DF not generated!")

Path(md_path).write_text(markdown,encoding='utf-8')