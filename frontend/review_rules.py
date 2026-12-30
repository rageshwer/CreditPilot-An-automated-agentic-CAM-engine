"""Fixed entry sections and mandatory checks. All arithmetic is in source units."""
from dataclasses import dataclass
from decimal import Decimal

from llm_extraction.bs_schema import BsStatementContext, BalanceSheetPeriodRaw
from llm_extraction.cf_schema import CfStatementContext, CashFlowPeriodRaw
from llm_extraction.pl_schema import PlStatementContext, ProfitLossPeriodRaw

SCHEMAS = {
    'bs': (BsStatementContext, BalanceSheetPeriodRaw),
    'pl': (PlStatementContext, ProfitLossPeriodRaw),
    'cf': (CfStatementContext, CashFlowPeriodRaw),
}
TOLERANCE = Decimal('0.02')


@dataclass(frozen=True)
class Section:
    label: str
    fields: str
    # Calculations run top to bottom. Negative terms subtract a signed charge.
    totals: tuple[tuple[str, str], ...] = ()
    hint: str = ''

    @property
    def keys(self):
        return self.fields.split()


BS = (
    Section('Equity', 'share_capital preference_share_capital reserves_and_surplus share_application_money '
            'proprietors_capital partners_capital partners_current_accounts drawings non_controlling_interest other_equity',
            (('total_equity', '*'),), 'Drawings are deducted. Enter only amounts outside closing capital.'),
    Section('Non-current liabilities', 'long_term_borrowings non_current_lease_liabilities non_current_trade_payables '
            'other_non_current_financial_liabilities long_term_provisions deferred_tax_liabilities other_non_current_liabilities',
            (('total_non_current_liabilities', '*'),)),
    Section('Current liabilities', 'short_term_borrowings current_maturities_of_long_term_debt current_lease_liabilities '
            'trade_payables msme_trade_payables other_trade_payables other_current_financial_liabilities '
            'short_term_provisions current_tax_liabilities other_current_liabilities',
            (('total_current_liabilities', '*'),
             ('total_liabilities', 'total_current_liabilities total_non_current_liabilities'),
             ('total_equity_and_liabilities', 'total_equity total_liabilities')),
            'Use trade payables or the MSME and other trade split.'),
    Section('Non-current assets', 'property_plant_equipment capital_wip right_of_use_assets investment_property '
            'goodwill intangible_assets intangible_assets_under_development non_current_investments '
            'non_current_trade_receivables long_term_loans_and_advances other_non_current_financial_assets '
            'deferred_tax_assets non_current_tax_assets other_non_current_assets',
            (('total_fixed_assets', 'property_plant_equipment capital_wip right_of_use_assets goodwill intangible_assets intangible_assets_under_development'),
             ('total_non_current_assets', '*')),
            'Keep goodwill separate only when excluded from intangibles.'),
    Section('Current assets', 'inventories current_investments trade_receivables cash_and_cash_equivalents cash_in_hand '
            'bank_balances other_bank_balances short_term_loans_and_advances other_current_financial_assets '
            'current_tax_assets other_current_assets',
            (('total_current_assets', '*'), ('total_assets', 'total_current_assets total_non_current_assets')),
            'Use cash and cash equivalents or the cash and bank split. Other bank balances are separate.'),
    Section('Borrowing disclosures', 'secured_loans unsecured_loans loans_from_related_parties cash_credit bank_overdraft',
            hint='Reference only. Allocate debt to the appropriate liability section above. These disclosures may overlap.'),
)

PL = (
    Section('Income', 'revenue_from_operations gross_sales sales_returns service_income contract_receipts '
            'other_operating_income interest_income other_income',
            (('net_sales', 'gross_sales sales_returns'), ('total_income', '*')),
            'Use operating revenue or its detailed split. Sales returns are deducted.'),
    Section('Direct costs', 'opening_stock purchases purchase_returns purchases_of_stock_in_trade cost_of_materials_consumed '
            'cost_of_services contract_costs changes_in_inventories direct_wages freight_inward power_and_fuel '
            'direct_expenses closing_stock other_direct_costs',
            (('cost_of_goods_sold', '*'), ('gross_profit', 'total_income -interest_income -other_income -cost_of_goods_sold')),
            'Use opening and closing stock or inventory change. Closing stock and purchase returns are deducted.'),
    Section('Operating expenses', 'employee_benefits_expense rent administrative_expenses selling_and_distribution_expenses '
            'directors_remuneration partners_remuneration interest_on_partners_capital other_expenses',
            (('operating_expenses', '*'), ('ebitda', 'gross_profit -operating_expenses'))),
    Section('Finance costs and depreciation', 'finance_costs interest_expense depreciation_and_amortization depreciation amortization other_finance_costs',
            (('operating_profit', 'ebitda -depreciation_and_amortization -depreciation -amortization'),
             ('total_expenses', 'cost_of_goods_sold operating_expenses finance_costs interest_expense other_finance_costs depreciation_and_amortization depreciation amortization'),
             ('profit_before_exceptional_items_and_tax', 'total_income -total_expenses')),
            'Use combined costs or their individual components.'),
    Section('Exceptional items and tax', 'exceptional_items extraordinary_items share_of_profit_of_associates_and_joint_ventures '
            'current_tax deferred_tax prior_period_tax other_tax_expense',
            (('profit_before_tax', 'profit_before_exceptional_items_and_tax -exceptional_items -extraordinary_items share_of_profit_of_associates_and_joint_ventures'),
             ('total_tax_expense', 'current_tax deferred_tax prior_period_tax other_tax_expense'),
             ('profit_from_continuing_operations', 'profit_before_tax -total_tax_expense')),
            'Enter charges as positive and credits or gains as negative. Share of profit is added.'),
    Section('Profit and comprehensive income', 'profit_from_discontinued_operations remeasurement_of_defined_benefit_plans other_comprehensive_items',
            (('profit_after_tax', 'profit_from_continuing_operations profit_from_discontinued_operations'),
             ('net_profit', 'profit_after_tax'), ('surplus_or_deficit', 'profit_after_tax'),
             ('total_other_comprehensive_income', 'remeasurement_of_defined_benefit_plans other_comprehensive_items'),
             ('total_comprehensive_income', 'profit_after_tax total_other_comprehensive_income'))),
    Section('Earnings per share', 'basic_eps diluted_eps basic_and_diluted_eps',
            hint='Per-share amounts stay in currency units. Use separate figures or the combined figure.'),
)

CF = (
    Section('Operating starting profit', 'profit_before_tax_continuing_operations profit_before_tax_discontinued_operations '
            'other_pre_tax_profit profit_after_tax',
            (('profit_before_tax', 'profit_before_tax_continuing_operations profit_before_tax_discontinued_operations other_pre_tax_profit'),),
            'Indirect method only. Use Other pre-tax profit for an unsplit starting profit, or use after-tax profit.'),
    Section('Operating adjustments', 'profit_or_loss_on_sale_of_fixed_assets profit_or_loss_on_sale_of_investments '
            'depreciation_and_amortization depreciation amortization provision_for_income_tax provisions_and_write_offs '
            'finance_costs interest_income dividend_income unrealized_exchange_difference other_operating_adjustments',
            (('operating_profit_before_working_capital_changes', 'profit_before_tax profit_after_tax *'),)),
    Section('Working capital', 'change_in_trade_payables change_in_long_term_provisions change_in_short_term_provisions '
            'change_in_provisions change_in_current_liabilities change_in_other_current_liabilities change_in_trade_receivables '
            'change_in_inventories change_in_long_term_loans_and_advances change_in_short_term_loans_and_advances '
            'change_in_other_current_assets other_working_capital_changes',
            (('change_in_working_capital', '*'),)),
    Section('Direct operating receipts and payments', 'cash_received_from_customers cash_paid_to_suppliers cash_paid_to_employees '
            'cash_paid_to_suppliers_and_employees other_direct_cash_flows',
            (('cash_generated_from_operations', 'operating_profit_before_working_capital_changes change_in_working_capital *'),),
            'For the indirect method leave these entries blank.'),
    Section('Operating cash flow', 'operating_interest_received operating_interest_paid operating_dividends_received '
            'direct_taxes_paid other_operating_cash_flows',
            (('net_cash_from_operating_activities', 'cash_generated_from_operations *'),)),
    Section('Investing cash flow', 'purchase_of_fixed_assets sale_of_fixed_assets purchase_of_intangible_assets purchase_of_investments '
            'sale_of_investments investment_in_bank_deposits maturity_of_bank_deposits loans_given loans_recovered '
            'investing_interest_received investing_dividends_received other_investing_cash_flows',
            (('net_cash_from_investing_activities', '*'),)),
    Section('Financing cash flow', 'proceeds_from_issue_of_shares share_buyback capital_introduced drawings proceeds_from_borrowings '
            'repayment_of_borrowings proceeds_from_long_term_borrowings repayment_of_long_term_borrowings '
            'proceeds_from_short_term_borrowings repayment_of_short_term_borrowings net_short_term_borrowings '
            'lease_payments financing_interest_paid financing_interest_received dividends_paid other_financing_cash_flows',
            (('net_cash_from_financing_activities', '*'),
             ('net_change_in_cash_and_cash_equivalents', 'net_cash_from_operating_activities net_cash_from_investing_activities net_cash_from_financing_activities'))),
    Section('Cash roll-forward', 'opening_cash_and_cash_equivalents exchange_rate_effect',
            (('closing_cash_and_cash_equivalents', 'opening_cash_and_cash_equivalents net_change_in_cash_and_cash_equivalents exchange_rate_effect'),)),
    Section('Closing cash components', 'cash_in_hand bank_current_accounts bank_deposits bank_overdraft other_cash_equivalents',
            (('total_cash_and_cash_equivalents', '*'),),
            'Use signed components. Enter overdraft as negative. If unsplit, enter closing cash in Other cash equivalents.'),
)
SECTIONS = {'bs': BS, 'pl': PL, 'cf': CF}
EPS = frozenset(PL[-1].keys)
EXCLUSIVE = {
    'bs': [('trade_payables', 'msme_trade_payables other_trade_payables'),
           ('cash_and_cash_equivalents', 'cash_in_hand bank_balances')],
    'pl': [('revenue_from_operations', 'gross_sales sales_returns service_income contract_receipts other_operating_income'),
           ('changes_in_inventories', 'opening_stock closing_stock'),
           ('finance_costs', 'interest_expense'), ('basic_and_diluted_eps', 'basic_eps diluted_eps')],
    'cf': [('profit_after_tax', 'profit_before_tax_continuing_operations profit_before_tax_discontinued_operations other_pre_tax_profit'),
           ('other_pre_tax_profit', 'profit_before_tax_continuing_operations profit_before_tax_discontinued_operations'),
           ('change_in_provisions', 'change_in_long_term_provisions change_in_short_term_provisions'),
           ('cash_paid_to_suppliers_and_employees', 'cash_paid_to_suppliers cash_paid_to_employees'),
           ('proceeds_from_borrowings', 'proceeds_from_long_term_borrowings proceeds_from_short_term_borrowings net_short_term_borrowings'),
           ('repayment_of_borrowings', 'repayment_of_long_term_borrowings repayment_of_short_term_borrowings net_short_term_borrowings'),
           ('net_short_term_borrowings', 'proceeds_from_short_term_borrowings repayment_of_short_term_borrowings')],
}
for kind in ('pl', 'cf'):
    EXCLUSIVE[kind].append(('depreciation_and_amortization', 'depreciation amortization'))


def label(key):
    return key.replace('_', ' ').capitalize().replace('eps', 'EPS').replace('Ebitda', 'EBITDA')


def evaluate(kind, entries):
    """Only whitelisted leaf amounts can affect totals. An empty sum contributes zero."""
    sections = SECTIONS[kind]
    values = {k: entries.get(k) for section in sections for k in section.keys}
    deductions = {'bs': {'drawings'}, 'pl': {'sales_returns', 'purchase_returns', 'closing_stock'}, 'cf': set()}
    zero = Decimal(0)

    def number(key):
        v = values[key] or zero
        return -abs(v) if key in deductions[kind] else v

    for section in sections:
        for parent, formula in section.totals:
            terms = formula.replace('*', section.fields).split()
            values[parent] = sum((-number(t[1:]) if t.startswith('-') else number(t) for t in terms), zero)

    checks = {}
    def present(keys):
        return any(values[k] is not None for k in keys)

    def nonzero(keys):
        return any(number(k) for k in keys)

    def reconcile(name, left, right):
        delta = number(left) - number(right)
        checks[name] = '' if abs(delta) <= TOLERANCE else f'Difference {delta:,.4f}'

    overlaps = [label(k) for k, split in EXCLUSIVE[kind] if number(k) and nonzero(split.split())]
    checks['No overlapping entries'] = 'Use one representation for ' + ', '.join(overlaps) if overlaps else ''
    if kind == 'bs':
        checks['Balance sheet inputs'] = '' if number('total_assets') > 0 and number('total_equity_and_liabilities') > 0 and nonzero(
            BS[0].keys + BS[1].keys + BS[2].keys) else 'Enter assets and funding'
        reconcile('Assets = equity + liabilities', 'total_assets', 'total_equity_and_liabilities')
    elif kind == 'cf':
        direct = present(CF[3].keys)
        indirect = present(CF[0].keys)
        method_ok = (direct and not present(CF[0].keys + CF[1].keys + CF[2].keys)) or (indirect and not direct)
        checks['One operating method'] = '' if method_ok else 'Choose starting profit or direct receipts and payments'
        checks['Opening and closing inputs'] = '' if present(CF[8].keys) and values['opening_cash_and_cash_equivalents'] is not None else 'Enter opening cash and closing components'
        reconcile('Opening + flows + FX = closing components', 'closing_cash_and_cash_equivalents', 'total_cash_and_cash_equivalents')
    else:
        costs = PL[1].keys + PL[2].keys + PL[3].keys
        checks['Income and cost inputs'] = '' if present(PL[0].keys) and present(costs) and nonzero(PL[0].keys + costs) else 'Enter income and expenses, including explicit zeros'
        for key, base in [('sales_returns', 'gross_sales'), ('purchase_returns', 'purchases')]:
            if number(key) or number(base):
                checks[label(key) + ' within gross amount'] = '' if abs(number(key)) <= number(base) else f'Check {label(base)} and returns'
        for key in ('gross_sales', 'purchases', 'opening_stock', 'closing_stock'):
            if number(key) < 0:
                checks[label(key)] = 'Enter a non-negative gross amount'
        checks['Expense convention'] = '' if values['total_expenses'] >= 0 else 'Enter expenses as charges and credits as negatives'
    return values, checks
