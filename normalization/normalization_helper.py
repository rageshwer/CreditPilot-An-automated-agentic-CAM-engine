"""
This is the helper script for the normalization process of the df. This contains the pydantic model and methods used for 
normalizing the tables.
"""
#===========================================================================================================================
# Importing libraries
#===========================================================================================================================

from dotenv import load_dotenv
load_dotenv()
import warnings
import random
warnings.filterwarnings('ignore')
from typing import Literal
from pydantic import BaseModel,Field,ConfigDict
from groq import Groq,RateLimitError
import re
import pandas as pd

#===========================================================================================================================
# Pydantic class for the structured output of our LLM
#===========================================================================================================================

class statement_context(BaseModel):
    model_config = ConfigDict(extra='forbid')
    currency : str = Field(description='Currency code like USD,EUR etc.')
    unit : Literal['UNITS','THOUSANDS','LAKHS','MILLIONS','CRORES'] = Field(description='Reported unit or scale of numbers'
                                                                                        ' in the statement.')
    period_cols : list[str] = Field(description='Columns representing the reporting period like FY25 or FY 2025-2026 etc')

#===========================================================================================================================
# LLM definition and usage
#===========================================================================================================================

client = Groq()
models = ['openai/gpt-oss-120b','openai/gpt-oss-20b','qwen/qwen3.8-27b']

def return_statement_context(mkd) -> statement_context:
    '''
    This method shuffles the above 3 model names and then goes in a loop trying each model and returning the 
    required output statement context. If all models hit rate limit, it raises RateLimiter Error.
    '''
    models_try = random.sample(models,3)
    for model in models_try:
        try:
            print(f'Trying model {model}..')
            response = client.chat.completions.create(
                model = model,
                messages=[{
                    'role': 'system',
                    'content':'''You are a precise financial and tabular document parser. 
                    Your task is to analyze the provided Markdown content and extract the currency, 
                    measurement unit, and all table columns representing time periods according to the provided
                    JSON schema.

                    Extraction Rules:
                    1. **Currency:** Look for currency symbols ($, €, £, ₹, ¥), ISO codes (USD, EUR, GBP, INR),
                    or text mentions in table headers, captions, footnotes, or surrounding paragraphs (e.g., 
                    "in USD", "all figures in Euros").
                    2. **Unit / Scale:** Identify the numerical scale applied to the figures (e.g., "in thousands", 
                    "in millions", "in billions", "in crores", "in lakhs", "000s", or "exact/unscaled" if numbers are 
                    written in full). Check table titles, subheaders, and parenthetical notes near column headers.
                    3. **Period Columns:** Identify every column header that represents a time period, date, fiscal 
                    year, quarter, or reporting window (e.g., "FY23", "FY2024", "Q1 2025", "2022A", "2023E", "As of 
                    March 31, 2024", "YoY %"). Preserve the exact column header string as written in the Markdown table.

                    Strict Constraints:
                    - Rely ONLY on the provided Markdown text. Do not assume or hallucinate a currency or 
                    unit if none is stated.
                    - If a currency/unit is not explicitly mentioned anywhere in the text, return 'INR'/'UNITS' as default.
                    - Ignore non-period columns (such as "Line Item", "Metric", "Notes", or "Particulars").'''
                        },{
                        'role':'user',
                        'content':mkd
                }],
                response_format={'type':'json_schema',
                                 'json_schema':{
                                     'name':'statement_context',
                                     'strict':True,
                                     'schema':statement_context.model_json_schema()
                                 }
                }
            )
            raw_json = response.choices[0].message.content
            return statement_context.model_validate_json(raw_json)
        
        except RateLimitError:
            print(f'Rate limit hit on model {model}. Trying next..')

    raise RuntimeError("All models' limit exhausted for the day.")

#===========================================================================================================================
# Deterministic cleaners of the dataframes
#===========================================================================================================================
'''
These methods select only the period columns out of the df and scale with the appropriate unit found by the LLM.
Only period columns contain actual figures while rest of the columns are strings. These strings will be handled later when
I validate and store these values in SQL DB.
'''
'''
NOTE : The statement's period columns should have numeric values and not % or ratios. Only numeric values. The ratios will
be calculated manually. The period column that contains ratios or % will distort numbers.
'''

SCALE_MULTIPLIERS: dict[str, float] = {
    "UNITS": 1.0,
    "THOUSANDS": 1_000.0,
    "LAKHS": 100_000.0,
    "MILLIONS": 1_000_000.0,
    "CRORES": 10_000_000.0,
}


def parse_number(raw: object) -> float | None:
    """Clean a numeric string into a float (parentheses/minus for negatives, commas stripped)."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None

    s = str(raw).strip()
    if not s or s.lower() in {"-", "--", "—", "–", "n/a", "na", "nil", "none", "nan"}:
        return None

    # Skip percentages or date-like strings
    if s.endswith("%") or re.fullmatch(r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}", s):
        return None

    is_negative = False
    if re.fullmatch(r"\(.*\)", s):
        is_negative = True
        s = s[1:-1].strip()
    elif s.endswith("-"):
        is_negative = True
        s = s[:-1].strip()
    elif s.startswith("-"):
        is_negative = True
        s = s[1:].strip()

    s = re.sub(r"(?i)\b(rs\.?|inr|usd|eur|gbp|₹|\$|€|£)\b", "", s)
    s = re.sub(r"[₹$€£,\s]", "", s)

    if not re.fullmatch(r"\d+(?:\.\d+)?", s):
        return None
    elif re.fullmatch(r"\d[\d,.]*\(\)", s):
        is_negative = True
        s = s[:-2].strip()

    val = float(s)
    return -abs(val) if is_negative else val


def _clean_and_scale_cell(cell: object, multiplier: float) -> float | None:
    """Parse a single period cell and apply the statement unit multiplier."""
    parsed = parse_number(cell)
    if parsed is None:
        return None
    return parsed * multiplier


def _resolve_period_columns(
    df: pd.DataFrame,
    period_cols: list[str],
    protected_cols: set[str],
) -> list[str]:
    """Match LLM-detected period column names to DataFrame columns while excluding protected text/note cols."""
    col_lookup = {str(col).strip().lower(): col for col in df.columns}
    matched_cols: list[str] = []

    for p_col in period_cols:
        col_name = p_col if p_col in df.columns else col_lookup.get(str(p_col).strip().lower())
        if col_name is None:
            continue
        if str(col_name).strip().lower() in protected_cols:
            continue
        if col_name not in matched_cols:
            matched_cols.append(col_name)

    return matched_cols


def normalize_period_columns(
    df: pd.DataFrame,
    context: statement_context,
    *,
    protected_cols: set[str] | None = None,
) -> pd.DataFrame:
    """
    Normalize only the identified period columns in place (cleaned + scaled numeric values).
    Line-item labels, notes, and any non-period/protected columns remain untouched.
    """
    norm_df = df.copy()
    multiplier = SCALE_MULTIPLIERS[context.unit]
    skip_cols = {
        "note",
        "notes",
        "note no",
        "note no.",
        "particulars",
        "line item",
        "line items",
        "description",
    }
    if protected_cols:
        skip_cols |= {c.strip().lower() for c in protected_cols}

    target_cols = _resolve_period_columns(norm_df, context.period_cols, skip_cols)

    for col in target_cols:
        norm_df[col] = norm_df[col].map(lambda cell: _clean_and_scale_cell(cell, multiplier))

    return norm_df
