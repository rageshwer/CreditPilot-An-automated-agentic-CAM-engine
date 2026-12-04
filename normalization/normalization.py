'''
This script normalizes the statement tables and stores them into artifacts/normalized_dataframes dir for
further use in validation and extraction.
'''

#===========================================================================================================================
# Importing libraries
#===========================================================================================================================

from pathlib import Path
from normalization_helper import return_statement_context
import pandas as pd
from normalization_helper import normalize_period_columns

#===========================================================================================================================
# Setting up paths
#===========================================================================================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

statements = ["bs", "cf", "pl"]
paths_dict={}

for name in statements:
    paths_dict[f'{name}_df_path'] = PROJECT_ROOT / "artifacts" / "parsed_dataframes" / f"{name}.csv"
    paths_dict[f'{name}_md_path'] = PROJECT_ROOT / "artifacts" / "parsed_md" / f"{name}.md"
    paths_dict[f'{name}_out_csv'] = PROJECT_ROOT / "artifacts" / "normalized_dataframes" / f"{name}.csv"
     
#===========================================================================================================================
# Loading parsed dataframes and md
#===========================================================================================================================

bs_df = pd.read_csv(paths_dict['bs_df_path'])
bs_md = paths_dict['bs_md_path'].read_text(encoding="utf-8")

cf_df = pd.read_csv(paths_dict['cf_df_path'])
cf_md = paths_dict['cf_md_path'].read_text(encoding="utf-8")

pl_df = pd.read_csv(paths_dict['pl_df_path'])
pl_md = paths_dict['pl_md_path'].read_text(encoding="utf-8")

#===========================================================================================================================
# BS Normalization
#===========================================================================================================================

bs_context = return_statement_context(bs_md)

# We use the period columns extracted by LLM, and normalize only that columns as only these columns have actual figures.
normalized_bs_df = normalize_period_columns(bs_df,bs_context)
normalized_bs_df.to_csv(paths_dict['bs_out_csv'],index=False)

#===========================================================================================================================
# CF Normalization
#===========================================================================================================================
cf_context = return_statement_context(cf_md)
normalized_cf_df = normalize_period_columns(cf_df,cf_context)
normalized_cf_df.to_csv(paths_dict['cf_out_csv'],index=False)

#===========================================================================================================================
# PL Normalization
#===========================================================================================================================
pl_context = return_statement_context(pl_md)
normalized_pl_df = normalize_period_columns(pl_df,pl_context)
normalized_pl_df.to_csv(paths_dict['pl_out_csv'],index=False)