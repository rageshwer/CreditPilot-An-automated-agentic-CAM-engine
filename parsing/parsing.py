"""
This script takes input the financial statement PDFs (balance sheet, cash flow, and profit and loss)
and produces CSV and full .md artifacts for each statement.
"""
#=================================================================================================================================
# Importing libraries
#=================================================================================================================================
from pathlib import Path
from parsing_helper import convert_to_df_md

#=================================================================================================================================
# Setting up paths
#=================================================================================================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent

statements = ["bs", "cf", "pl"]

for name in statements:
    pdf_path = PROJECT_ROOT / "data" / f"{name}.pdf"
    csv_path = PROJECT_ROOT / "artifacts" / "parsed_dataframes" / f"{name}.csv"
    md_path = PROJECT_ROOT / "artifacts" / "parsed_md" / f"{name}.md"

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
