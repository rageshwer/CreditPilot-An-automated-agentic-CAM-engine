from dataclasses import dataclass

@dataclass(frozen=True)
class Group:
    label: str
    # Formulas contain only dependencies beyond the children declared on Field.
    # Each child contributes once to its parent. A minus sign subtracts a term.
    formulas: dict[str, str]
    hint: str = ''
    reference: str = ''

LAYOUT = {
    'bs': (
        Group('Equity', {
            'total_equity': '',
        },
              'Drawings are deducted. Enter only amounts outside closing capital.'),
        Group('Non-current liabilities', {
            'total_non_current_liabilities': '',
        }),
        Group('Current liabilities', {
            'total_current_liabilities': '',
            'total_liabilities': 'total_current_liabilities total_non_current_liabilities',
            'total_equity_and_liabilities': 'total_equity total_liabilities',
        },
              'Use trade payables or the MSME and other trade split.'),
        Group('Non-current assets', {
            'total_fixed_assets': '',
            'total_non_current_assets': 'total_fixed_assets',
        },
              'Keep goodwill separate only when excluded from intangibles.'),
        Group('Current assets', {
            'total_current_assets': '',
            'total_assets': 'total_current_assets total_non_current_assets',
        },
              'Use cash and cash equivalents or the cash and bank split. Other bank balances are separate.'),
        Group('Borrowing disclosures', {},
              'Reference only. Allocate debt to the appropriate liability section above. These disclosures may overlap.', reference='borrowing_disclosures'),
    ),
    'pl': (
        Group('Income', {
            'net_sales': '',
            'total_income': 'net_sales',
        },
              'Use operating revenue or its detailed split. Sales returns are deducted.'),
        Group('Direct costs', {
            'cost_of_goods_sold': '',
            'gross_profit': 'total_income -interest_income -other_income -cost_of_goods_sold',
        },
              'Use opening and closing stock or inventory change. Closing stock and purchase returns are deducted.'),
        Group('Operating expenses', {
            'operating_expenses': '',
            'ebitda': 'gross_profit -operating_expenses',
        }),
        Group('Finance costs and depreciation', {
            'operating_profit': 'ebitda -depreciation_and_amortization -depreciation -amortization',
            'total_expenses': 'cost_of_goods_sold operating_expenses',
            'profit_before_exceptional_items_and_tax': 'total_income -total_expenses',
        },
              'Use combined costs or their individual components.'),
        Group('Exceptional items and tax', {
            'profit_before_tax': 'profit_before_exceptional_items_and_tax',
            'total_tax_expense': '',
            'profit_from_continuing_operations': 'profit_before_tax -total_tax_expense',
        },
              'Enter charges as positive and credits or gains as negative. Share of profit is added.'),
        Group('Profit and comprehensive income', {
            'profit_after_tax': 'profit_from_continuing_operations',
            'net_profit': 'profit_after_tax',
            'surplus_or_deficit': 'profit_after_tax',
            'total_other_comprehensive_income': '',
            'total_comprehensive_income': 'profit_after_tax total_other_comprehensive_income',
        }),
        Group('Earnings per share', {},
              'Per-share amounts stay in currency units. Use separate figures or the combined figure.', reference='earnings_per_share'),
    ),
    'cf': (
        Group('Operating starting profit', {
            'profit_before_tax': '',
        },
              'Indirect method only. Use Other pre-tax profit for an unsplit starting profit, or use after-tax profit.'),
        Group('Operating adjustments', {
            'operating_profit_before_working_capital_changes': 'profit_before_tax',
        }),
        Group('Working capital', {
            'change_in_working_capital': '',
        }),
        Group('Direct operating receipts and payments', {
            'cash_generated_from_operations': 'operating_profit_before_working_capital_changes change_in_working_capital',
        },
              'For the indirect method leave these entries blank.'),
        Group('Operating cash flow', {
            'net_cash_from_operating_activities': 'cash_generated_from_operations',
        }),
        Group('Investing cash flow', {
            'net_cash_from_investing_activities': '',
        }),
        Group('Financing cash flow', {
            'net_cash_from_financing_activities': '',
            'net_change_in_cash_and_cash_equivalents': 'net_cash_from_operating_activities net_cash_from_investing_activities net_cash_from_financing_activities',
        }),
        Group('Cash roll-forward', {
            'closing_cash_and_cash_equivalents': 'net_change_in_cash_and_cash_equivalents',
        }),
        Group('Closing cash components', {
            'total_cash_and_cash_equivalents': '',
        },
              'Use signed components. Enter overdraft as negative. If unsplit, enter closing cash in Other cash equivalents.'),
    ),
}


