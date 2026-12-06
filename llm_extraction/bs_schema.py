"""
This module defines the Pydantic models for extracting structured data from a Balance Sheet markdown file (bs.md).
The models capture the raw copied string values for various financial statement line items across different reporting periods,
along with metadata such as currency and unit scale.
"""
#===============================================================================================================================
# Importing Libraries
#===============================================================================================================================
from typing import Literal
from pydantic import BaseModel, Field
from pydantic import ConfigDict

#===============================================================================================================================
# Structured Balance Sheet Extraction Output Format:
#===============================================================================================================================

class BalanceSheetPeriodRaw(BaseModel):
    """Exact raw copied strings from the Balance Sheet markdown for a single period."""

    model_config = ConfigDict(extra='forbid')
    period_label: str = Field(
        description="Exact period/date column header from the table, e.g., 'As at 31.03.2025'"
    )

    # --- Equity ---
    share_capital: str | None = Field(default=None, description="raw copied string for Share Capital / Equity Share Capital")
    reserves_and_surplus: str | None = Field(default=None, description="raw copied string for Reserves and Surplus / Other Equity")
    total_equity: str | None = Field(default=None, description="raw copied string for Total Equity / Shareholders' Funds")

    # --- Non-Current Liabilities ---
    long_term_borrowings: str | None = Field(default=None, description="raw copied string for Long-Term / Non-Current Borrowings")
    other_non_current_liabilities: str | None = Field(
        default=None, description="raw copied string for Deferred Tax Liabilities, Long-Term Provisions, and Other Non-Current Liabilities"
    )
    total_non_current_liabilities: str | None = Field(default=None, description="raw copied string for Total Non-Current Liabilities")

    # --- Current Liabilities ---
    short_term_borrowings: str | None = Field(default=None, description="raw copied string for Short-Term / Current Borrowings")
    trade_payables: str | None = Field(default=None, description="raw copied string for Trade Payables / Sundry Creditors")
    short_term_provisions: str | None = Field(default=None, description="raw copied string for Short-Term / Current Provisions")
    other_current_liabilities: str | None = Field(default=None, description="raw copied string for Other Current Liabilities")
    total_current_liabilities: str | None = Field(default=None, description="raw copied string for Total Current Liabilities")

    # --- Balance Check Total (Liabilities Side) ---
    total_equity_and_liabilities: str | None = Field(default=None, description="raw copied string for Total Equity and Liabilities")

    # --- Non-Current Assets ---
    property_plant_equipment: str | None = Field(default=None, description="raw copied string for Property, Plant and Equipment / Fixed Assets")
    capital_wip: str | None = Field(default=None, description="raw copied string for Capital Work-in-Progress (CWIP)")
    intangible_assets: str | None = Field(default=None, description="raw copied string for Intangible Assets / Goodwill")
    non_current_investments: str | None = Field(default=None, description="raw copied string for Non-Current Investments")
    other_non_current_assets: str | None = Field(default=None, description="raw copied string for Long-Term Loans & Advances / Other Non-Current Assets")
    total_non_current_assets: str | None = Field(default=None, description="raw copied string for Total Non-Current Assets")

    # --- Current Assets ---
    inventories: str | None = Field(default=None, description="raw copied string for Inventories / Stock-in-Trade")
    trade_receivables: str | None = Field(default=None, description="raw copied string for Trade Receivables / Sundry Debtors")
    cash_and_cash_equivalents: str | None = Field(default=None, description="raw copied string for Cash and Cash Equivalents / Bank Balances")
    other_current_assets: str | None = Field(default=None, description="raw copied string for Short-Term Loans & Advances / Other Current Assets")
    total_current_assets: str | None = Field(default=None, description="raw copied string for Total Current Assets")

    # --- Balance Check Total (Assets Side) ---
    total_assets: str | None = Field(default=None, description="raw copied string for Total Assets")

#===============================================================================================================================
# Statement Context Model:
#===============================================================================================================================

class StatementContext(BaseModel):
    '''This Pydantic model captures the context of the financial statement, including currency, unit scale, and 
    reporting periods.'''

    model_config = ConfigDict(extra='forbid')
    currency : str = Field(description='Currency code like USD,EUR etc.')
    unit : Literal['UNITS','THOUSANDS','LAKHS','MILLIONS','CRORES'] = Field(description='Reported unit or scale of numbers'
                                                                                        ' in the statement.')
    periods : list[BalanceSheetPeriodRaw] = Field(description='List of BalanceSheetPeriodRaw objects representing each reporting ' \
                                                                'period in the statement with their respective raw copied values.')