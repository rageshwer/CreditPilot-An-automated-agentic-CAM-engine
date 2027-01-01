import json
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import sys
from dataclasses import dataclass
from shared.layout.review_sections import SECTIONS

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'artifacts'
# Streamlit puts frontend/ on the import path when launched as a script.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TOLERANCE = Decimal('0.02')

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

SCALES = dict(UNITS=1, HUNDREDS=100, THOUSANDS=1000, LAKHS=100_000,
              MILLIONS=1_000_000, CRORES=10_000_000, BILLIONS=1_000_000_000)
# ISO 4217 codes, excluding test and no-currency codes.
CURRENCIES = frozenset("""
AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BHD BIF BMD BND BOB BOV BRL BSD
BTN BWP BYN BZD CAD CDF CHE CHF CHW CLF CLP CNY COP COU CRC CUP CVE CZK DJF DKK
DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF
IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP
LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN NAD
NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD
SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD
TWD TZS UAH UGX USD USN UYI UYU UYW UZS VED VES VND VUV WST XAD XAF XAG XAU XBA
XBB XBC XBD XCD XCG XDR XOF XPD XPF XPT XSU XUA YER ZAR ZMW ZWG
""".split())


def amount(raw):
    if raw is None or not str(raw).strip():
        return None
    if isinstance(raw, float):
        raw = format(Decimal(str(raw)), "f")
    text = str(raw).strip().replace('−', '-')
    if text in {'-', '–', '—'}:
        return Decimal(0)
    if text.startswith('(') and text.endswith(')'):
        text = '-' + text[1:-1].strip()
    text = re.sub(r'^([+-])\s+', r'\1', text)
    if not re.fullmatch(r'[+-]?(?:(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?|\.\d+)', text):
        raise ValueError(f'Correct invalid amount {raw!r}')
    value = Decimal(text.replace(',', ''))
    if len(value.as_tuple().digits) > 19 or value.as_tuple().exponent < -8:
        raise ValueError('Use up to 19 digits and 8 decimal places')
    return value


def parse_date(header):
    text = re.sub(r'(?<=\d)(?:st|nd|rd|th)\b', '', header, flags=re.I)
    parts = re.findall(r'\b(?:\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{1,2}[-./ ](?:\d{1,2}|[A-Za-z]+)[-./ ,]+\d{4})\b', text)
    if len(parts) == 1:
        for fmt in ('%d %m %Y', '%Y %m %d', '%d %b %Y', '%d %B %Y'):
            try:
                return datetime.strptime(re.sub(r'[-./ ,]+', ' ', parts[0]), fmt).date()
            except ValueError:
                pass
    return None


def json_number(value):
    if value is None:
        return None
    if value == value.to_integral_value():
        return int(value)
    result = float(value)
    if Decimal(str(result)) != value:
        raise ValueError('Amount exceeds safe fractional JSON precision')
    return result


def verify(kind, statement, dates, table):
    scale = statement['unit']
    result = dict(statement, periods=[])
    result.pop('raw_unit_label', None)
    errors, totals = [], {}
    if not statement['entity_name'].strip():
        errors.append('Enter the entity name.')
    if statement['currency'] not in CURRENCIES:
        errors.append('Enter a valid currency code.')
    if not scale:
        errors.append('Choose a source unit.')
    if None in dates or len(set(dates)) != len(dates):
        errors.append('Enter a distinct reporting date for each column.')
    if kind == "bs" and not statement.get("business_type"):
        errors.append("Select the nature of business.")

    fields = [key for section in SECTIONS[kind] for key in section.keys]
    for day, column in zip(dates, table.columns):
        entries = {}
        for key, raw in table[column].fillna("").items():
            try:
                entries[key] = amount(raw)
            except ValueError as exc:
                errors.append(f'{column} · {label(key)} · {exc}')
        if entries.keys() != set(fields):
            continue
        values, checks = evaluate(kind, entries)
        totals[column] = {k: str(v) for k, v in values.items() if k not in entries}
        errors.extend(f'{column} · {name} · {msg}' for name, msg in checks.items() if msg)
        if errors:
            continue
        result['periods'].append({'date': day.isoformat(), **values})
    return errors, totals, None if errors else result


def save(kind, result):
    scale = result['unit']
    output = dict(result, source_scale=scale, unit='UNITS', periods=[])
    for period in result['periods']:
        row = {'date': period['date']}
        for key, value in period.items():
            if key == 'date':
                continue
            if value is not None and key not in EPS:
                value *= SCALES[scale]
            row[key] = json_number(value)
        output['periods'].append(row)
    path = ARTIFACTS / 'verified_json' / f'{kind}.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
