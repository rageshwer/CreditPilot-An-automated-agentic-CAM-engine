"""Schema-driven entry sections and mandatory checks. All arithmetic is in source units."""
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
    keys: tuple[str, ...]
    totals: tuple[tuple[str, str], ...]
    hint: str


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


def build_sections(kind, model):
    """Bind period fields to parents once, before rendering or approving a review."""
    layout = LAYOUT[kind]
    totals = {key for group in layout for key in group.formulas}
    references = {group.reference for group in layout if group.reference}
    parents = {key.removeprefix('total_'): key for key in totals}
    parents.update({key: key for key in totals | references})
    fields = {}
    for key, field in model.model_fields.items():
        if key in {'period_label', 'additional_lines'}:
            continue
        if key == 'date':
            raise ValueError('date is reserved for the verified reporting date')
        meta = field.json_schema_extra or {}
        if key in totals:
            if 'parent' in meta:
                raise ValueError(f'{model.__name__}.{key} is already a calculated total')
            continue
        fields[key] = meta.get('parent')
    for key, parent in model.review_only.items():
        # A fallback can later become an extracted field without duplicating it.
        fields.setdefault(key, parent)

    children = {key: [] for key in totals | references}
    for key, parent in fields.items():
        if not isinstance(parent, str) or parent not in parents:
            raise ValueError(f'{model.__name__}.{key} needs a valid parent, got {parent!r}')
        children[parents[parent]].append(key)

    sections = []
    for group in layout:
        keys = []
        formulas = []
        if group.reference:
            keys.extend(children[group.reference])
        for parent, dependencies in group.formulas.items():
            keys.extend(children[parent])
            terms = dependencies.split()
            for key in children[parent]:
                # These P&L rows use positive charges and negative gains.
                subtract = kind == 'pl' and key in {'exceptional_items', 'extraordinary_items'}
                terms.append('-' + key if subtract else key)
            formulas.append((parent, ' '.join(terms)))
        sections.append(Section(group.label, tuple(keys), tuple(formulas), group.hint))
    return tuple(sections)


SECTIONS = {kind: build_sections(kind, model) for kind, (_, model) in SCHEMAS.items()}
EPS = frozenset(SECTIONS['pl'][-1].keys)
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
            terms = formula.split()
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
            sections[0].keys + sections[1].keys + sections[2].keys) else 'Enter assets and funding'
        reconcile('Assets = equity + liabilities', 'total_assets', 'total_equity_and_liabilities')
    elif kind == 'cf':
        direct = present(sections[3].keys)
        indirect = present(sections[0].keys + ('profit_after_tax',))
        method_ok = (direct and not present(sections[0].keys + sections[1].keys + sections[2].keys)) or (indirect and not direct)
        checks['One operating method'] = '' if method_ok else 'Choose starting profit or direct receipts and payments'
        checks['Opening and closing inputs'] = '' if present(sections[8].keys) and values['opening_cash_and_cash_equivalents'] is not None else 'Enter opening cash and closing components'
        reconcile('Opening + flows + FX = closing components', 'closing_cash_and_cash_equivalents', 'total_cash_and_cash_equivalents')
    else:
        costs = sections[1].keys + sections[2].keys + sections[3].keys
        checks['Income and cost inputs'] = '' if present(sections[0].keys) and present(costs) and nonzero(sections[0].keys + costs) else 'Enter income and expenses, including explicit zeros'
        for key, base in [('sales_returns', 'gross_sales'), ('purchase_returns', 'purchases')]:
            if number(key) or number(base):
                checks[label(key) + ' within gross amount'] = '' if abs(number(key)) <= number(base) else f'Check {label(base)} and returns'
        for key in ('gross_sales', 'purchases', 'opening_stock', 'closing_stock'):
            if number(key) < 0:
                checks[label(key)] = 'Enter a non-negative gross amount'
        checks['Expense convention'] = '' if values['total_expenses'] >= 0 else 'Enter expenses as charges and credits as negatives'
    return values, checks
