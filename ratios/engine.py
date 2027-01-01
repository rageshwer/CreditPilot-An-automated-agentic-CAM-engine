"""Deterministic analysis of normalized statement snapshots, without model calls."""
from datetime import date, timedelta
from decimal import Decimal
from shared.layout.review_sections import SECTIONS

BUSINESSES = ('MANUFACTURING', 'TRADING', 'SERVICES', 'CONSTRUCTION', 'REAL_ESTATE', 'MIXED', 'OTHER')
D = Decimal

def combine(*values):
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def difference(a, b):
    return a - b if a is not None and b is not None else None


def inputs(rows):
    """Resolve alternative disclosures. Never sum reference debt with booked debt."""
    bs, pl, cf = rows
    def get(row, key):
        value = row.get(key)
        return D(str(value)) if value is not None else None

    def subtotal(row, keys):
        return combine(*(get(row, k) for k in keys.split()))

    def alternative(row, key, split):
        value = get(row, key)
        return value if value is not None else subtotal(row, split)

    data = {}
    for kind, row in zip(('bs', 'pl', 'cf'), rows):
        for key in row.keys() - {'date'}:
            data[f'{kind}.{key}'] = get(row, key)
        # Review totals can be zero solely because every underlying leaf was blank.
        for section in SECTIONS[kind]:
            for key, formula in section.totals:
                terms = [term.lstrip('-') for term in formula.split()]
                if not any(data.get(f'{kind}.{k}') is not None for k in terms):
                    if data.get(f'{kind}.{key}') == 0:
                        data[f'{kind}.{key}'] = None
    revenue = get(pl, 'revenue_from_operations')
    if revenue is None:
        revenue = combine(data.get('pl.net_sales'), subtotal(pl, 'service_income contract_receipts other_operating_income'))
    cash = alternative(bs, 'cash_and_cash_equivalents', 'cash_in_hand bank_balances')
    debt = subtotal(bs, 'long_term_borrowings short_term_borrowings current_maturities_of_long_term_debt '
                        'current_lease_liabilities non_current_lease_liabilities')
    intangible = subtotal(bs, 'goodwill intangible_assets intangible_assets_under_development')
    equity = data.get('bs.total_equity')
    ca, cl = data.get('bs.total_current_assets'), data.get('bs.total_current_liabilities')
    da = alternative(pl, 'depreciation_and_amortization', 'depreciation amortization')
    capex = subtotal(cf, 'purchase_of_fixed_assets purchase_of_intangible_assets')
    pat = get(pl, 'profit_after_tax')
    purchases = subtotal(pl, 'purchases purchases_of_stock_in_trade')
    data.update(
        revenue=revenue, cash=cash, debt=debt, net_debt=difference(debt, cash),
        intangibles=intangible, tangible_net_worth=difference(equity, intangible),
        outside_liabilities=data.get('bs.total_liabilities'),
        working_capital=difference(ca, cl), capital_employed=difference(data.get('bs.total_assets'), cl),
        quick_assets=difference(ca, get(bs, 'inventories')),
        payables=alternative(bs, 'trade_payables', 'msme_trade_payables other_trade_payables'),
        purchases=purchases - (get(pl, 'purchase_returns') or 0) if purchases is not None else None,
        finance=alternative(pl, 'finance_costs', 'interest_expense other_finance_costs'),
        gross_cash_accrual_proxy=pat + da if pat is not None and da is not None else None,
        capex=-capex if capex is not None else None,
        dividends=-get(cf, 'dividends_paid') if cf.get('dividends_paid') is not None else None,
        withdrawals=-get(cf, 'drawings') if cf.get('drawings') is not None else None,
        partner_capital=subtotal(bs, 'partners_capital partners_current_accounts'),
        basic_eps=alternative(pl, 'basic_eps', 'basic_and_diluted_eps'),
        diluted_eps=alternative(pl, 'diluted_eps', 'basic_and_diluted_eps'),
    )
    data['net_trade_working_capital'] = difference(
        combine(get(bs, 'inventories'), get(bs, 'trade_receivables')), data['payables'])
    data['free_cash_flow'] = difference(data.get('cf.net_cash_from_operating_activities'), data['capex'])
    return data


def metrics(current, previous, entity, business):
    results = {}
    values = current.copy()
    def record(name, value, unit, formula, reason=None):
        values[name] = value
        results[name] = dict(value=str(round(value, 6)) if value is not None else None,
                             unit=unit, formula=formula, reason=reason)

    def amount(name, formula, unit='currency'):
        value = values.get(name)
        record(name, value, unit, formula, None if value is not None else 'Missing inputs for ' + formula)

    def ratio(name, num, den, unit='x', average=False):
        a, b = values.get(num), values.get(den)
        base = f'average({den})' if average else den
        formula = f'{num} / {base}' + (' * 100' if unit == '%' else '')
        reason = None
        if a is None or b is None:
            reason = 'Missing ' + ', '.join(k for k in (num, den) if values.get(k) is None)
        elif average and previous.get(den) is None:
            reason = 'Missing opening ' + den
        else:
            if average:
                b = (b + previous[den]) / 2
            if b <= 0:
                reason = 'Non-positive ' + base
        if unit == 'days' and reason and den in results:
            reason = results[den]['reason'] or reason
        record(name, None if reason else a / b * (100 if unit == '%' else 1), unit, formula, reason)

    def pct(name, num, den):
        ratio(name, num, den, '%')

    def missing(name, reason, unit='x'):
        record(name, None, unit, None, reason)

    for name, formula in {
        'revenue': 'operating revenue or net sales plus service, contract and other operating income',
        'cash': 'cash equivalents or cash in hand plus bank balances',
        'debt': 'reported borrowings + current maturities + lease liabilities',
        'net_trade_working_capital': 'reported inventory and trade receivables less trade payables',
        'net_debt': 'debt - cash', 'outside_liabilities': 'bs.total_liabilities',
        'intangibles': 'goodwill + intangible assets including development',
        'tangible_net_worth': 'bs.total_equity - intangibles',
        'working_capital': 'bs.total_current_assets - bs.total_current_liabilities',
        'capital_employed': 'bs.total_assets - bs.total_current_liabilities',
        'gross_cash_accrual_proxy': 'pl.profit_after_tax + depreciation and amortization',
        'capex': 'negative of signed fixed and intangible asset purchases',
        'free_cash_flow': 'cf.net_cash_from_operating_activities - capex',
        'payables': 'trade payables or MSME plus other trade payables',
        'purchases': 'purchases + stock-in-trade purchases - purchase returns',
        'finance': 'finance costs or interest plus other finance costs',
        'quick_assets': 'bs.total_current_assets - bs.inventories',
    }.items():
        amount(name, formula)
    missing('adjusted_tangible_net_worth', 'Requires approved lender adjustments and subordination evidence', 'currency')
    missing('dscr', 'Requires scheduled principal, interest due and cash available for debt service')
    missing('fixed_charge_coverage', 'Requires fixed charge schedule and lease treatment')
    cl, equity, assets = 'bs.total_current_liabilities', 'bs.total_equity', 'bs.total_assets'
    pat, ebit, ebitda = 'pl.profit_after_tax', 'pl.operating_profit', 'pl.ebitda'
    cfo = 'cf.net_cash_from_operating_activities'
    for name, num, den in [
        ('long_term_debt_to_equity','bs.long_term_borrowings',equity),
        ('debt_to_cash_accrual_proxy','debt','gross_cash_accrual_proxy'),
        ('current_ratio','bs.total_current_assets',cl), ('quick_ratio','quick_assets',cl),
        ('cash_ratio','cash',cl), ('debt_to_equity','debt',equity),
        ('debt_to_tnw','debt','tangible_net_worth'), ('tol_to_tnw','outside_liabilities','tangible_net_worth'),
        ('tol_to_equity','outside_liabilities',equity), ('debt_to_ebitda','debt',ebitda),
        ('net_debt_to_ebitda','net_debt',ebitda), ('interest_coverage',ebit,'pl.interest_expense'),
        ('finance_cost_coverage',ebit,'finance'), ('ebitda_finance_coverage',ebitda,'finance'),
        ('cash_accrual_to_debt_proxy','gross_cash_accrual_proxy','debt'),
        ('cfo_to_pat',cfo,pat), ('cfo_to_debt',cfo,'debt'), ('cfo_to_current_liabilities',cfo,cl),
        ('capex_coverage',cfo,'capex'), ('debt_to_cfo','debt',cfo),
    ]:
        ratio(name, num, den)
    for name, num, den in [
        ('working_capital_to_revenue','working_capital','revenue'),
        ('trade_working_capital_to_revenue','net_trade_working_capital','revenue'),
        ('finance_cost_to_revenue','finance','revenue'),
        ('capex_to_revenue','capex','revenue'),
        ('receivables_to_current_assets','bs.trade_receivables','bs.total_current_assets'),
        ('liabilities_to_assets','outside_liabilities',assets),
        ('debt_to_assets','debt',assets), ('equity_to_assets',equity,assets),
        ('short_term_borrowing_share','bs.short_term_borrowings','debt'),
        ('related_party_loans_to_debt','bs.loans_from_related_parties','debt'),
        ('effective_tax_rate','pl.total_tax_expense','pl.profit_before_tax'),
        ('cfo_to_ebitda',cfo,ebitda), ('intangibles_to_equity','intangibles',equity),
    ]:
        pct(name, num, den)
    for name, key in [('gross','pl.gross_profit'), ('ebitda',ebitda), ('ebit',ebit),
                      ('pre_tax','pl.profit_before_tax'), ('net',pat), ('cfo',cfo),
                      ('free_cash_flow','free_cash_flow')]:
        pct(name+'_margin', key, 'revenue')
    for name, num, den in [('roa',pat,assets), ('return_on_net_worth',pat,equity),
                            ('roce',ebit,'capital_employed')]:
        ratio(name, num, den, '%', average=True)
    for name, key in [('asset',assets), ('fixed_asset','bs.total_fixed_assets'),
                      ('working_capital','working_capital')]:
        ratio(name+'_turnover','revenue',key,average=True)
    for name, flow, balance in [('inventory','pl.cost_of_goods_sold','bs.inventories'),
                                ('receivable','revenue','bs.trade_receivables'),
                                ('payable','purchases','payables')]:
        turn = name+'_turnover'
        ratio(turn, flow, balance, average=True)
        values['365'] = D(365)
        ratio(name+'_days','365',turn,'days')
    for name, left, right, sign in [('operating_cycle','inventory_days','receivable_days',1),
                                    ('cash_conversion_cycle','operating_cycle','payable_days',-1)]:
        a,b = values[left], values[right]
        valid = a is not None and b is not None
        record(name, a + sign*b if valid else None, 'days', left + (' + ' if sign==1 else ' - ') + right,
               None if valid else 'Missing cycle component')
    for name, key in [('revenue','revenue'), ('ebitda',ebitda), ('pat',pat), ('net_worth',equity),
                      ('debt','debt'), ('asset',assets), ('cfo',cfo), ('receivables','bs.trade_receivables'),
                      ('inventory','bs.inventories')]:
        old = previous.get(key)
        delta = difference(values.get(key),old)
        valid = delta is not None and old > 0
        record(name+'_growth',delta/old*100 if valid else None,'%',f'YoY change in {key} / prior {key} * 100',
               None if valid else 'Requires current value and positive prior-year base')

    if entity == 'COMPANY':
        for key in ('basic_eps','diluted_eps'):
            amount(key, 'pl.'+key+' or combined EPS', 'currency/share')
        amount('dividends','-cf.dividends_paid')
        pct('cash_dividend_payout','dividends',pat)
        pct('reserves_to_share_capital','bs.reserves_and_surplus','bs.share_capital')
        pct('director_remuneration_to_revenue','pl.directors_remuneration','revenue')
        missing('promoter_loans_to_debt','Requires separately classified promoter loans','%')
        payout = values['cash_dividend_payout']
    elif entity in ('PROPRIETORSHIP','PARTNERSHIP','LLP'):
        capital = 'bs.proprietors_capital' if entity == 'PROPRIETORSHIP' else 'partner_capital'
        amount('withdrawals','-cf.drawings')
        pct('drawings_to_profit','withdrawals',pat)
        pct('drawings_to_capital','withdrawals',capital)
        ratio('return_on_owner_capital',pat,capital,'%',average=True)
        ratio('debt_to_owner_capital','debt',capital)
        payout = values['drawings_to_profit']
        if entity != 'PROPRIETORSHIP':
            amount('partner_capital','partners capital plus current accounts')
            pct('partner_remuneration_to_ebit','pl.partners_remuneration',ebit)
            pct('partner_interest_to_ebit','pl.interest_on_partners_capital',ebit)
            missing('partner_loans_to_debt','Requires separately classified partner loans','%')
            missing('partner_funding_share','Requires partner loans and funding classification','%')
        if entity == 'LLP':
            missing('contribution_fulfilment','Requires agreed and actual LLP contributions','%')
            pct('surplus_to_equity','bs.reserves_and_surplus',equity)
    else:
        payout = None
    if entity in ('COMPANY','PROPRIETORSHIP','PARTNERSHIP','LLP'):
        record('cash_retention_proxy',100-payout if payout is not None else None,'%',
               '100 - cash payout or drawings percentage',None if payout is not None else 'Missing payout ratio')
    missing('contingent_liabilities_to_tnw','Requires contingent liability notes','%')
    missing('related_party_advances_to_tnw','Requires classified related party advances','%')
    sector = {
        'MANUFACTURING': [('materials','cost_of_materials_consumed'),('power','power_and_fuel'),('wages','direct_wages')],
        'SERVICES': [('employee_cost','employee_benefits_expense'),('service_cost','cost_of_services')],
        'TRADING': [('stock_purchases','purchases_of_stock_in_trade')],
        'CONSTRUCTION': [('contract_receipts','contract_receipts'),('contract_cost','contract_costs')],
        'REAL_ESTATE': [('contract_cost','contract_costs')],
    }
    for kind, items in sector.items():
        if business in (kind,'MIXED'):
            for label, key in items:
                pct(label+'_to_revenue','pl.'+key,'revenue')
    if business in ('MANUFACTURING','MIXED'):
        pct('plant_to_assets','bs.property_plant_equipment',assets)
        missing('wip_days','Requires separate production WIP and production costs','days')
        missing('raw_material_days','Requires raw material inventory split','days')
    if business in ('TRADING','REAL_ESTATE','MIXED'):
        pct('inventory_to_assets','bs.inventories',assets)
    if business in ('CONSTRUCTION','REAL_ESTATE','MIXED'):
        missing('project_leverage','Requires project debt and project equity')
        missing('retention_to_receivables','Requires retention amounts','%')
    return results


def analyze(statements, entity, business):
    docs = [statements[k] for k in ('bs', 'pl', 'cf')]
    if entity not in {'COMPANY','LLP','PARTNERSHIP','PROPRIETORSHIP','HUF','SOCIETY','COOPERATIVE','TRUST','OTHER'}:
        raise ValueError('Select a valid enterprise type.')
    if business not in BUSINESSES:
        raise ValueError('Select a valid nature of business.')
    if any(doc.get('unit') != 'UNITS' for doc in docs):
        raise ValueError('Use verified statements in currency units.')
    if len({doc['currency'] for doc in docs}) != 1:
        raise ValueError('Statement currencies differ. Review before combining.')
    if len({' '.join(doc['entity_name'].casefold().split()) for doc in docs}) != 1:
        raise ValueError('Statement entity names differ. Review before combining.')
    scopes = [doc.get('reporting_scope') for doc in docs]
    if len(set(scopes) - {None}) > 1:
        raise ValueError('Cannot combine standalone and consolidated figures.')
    warnings = [
        'Turnover days assume annual flows and 365 days. Check duration before using growth and returns.',
        'Receivable and payable turnover use operating revenue and reported net purchases as credit proxies.',
        'Component sums include disclosed amounts only. Check partial debt, intangibles and capex disclosures.',
        'Capital and liabilities use book classifications. No lender adjustments applied.',
    ]
    if None in scopes:
        warnings.append('Reporting scope unconfirmed for one or more statements.')
    indexed = []
    for doc in docs:
        index = {date.fromisoformat(row['date']): row for row in doc['periods']}
        if len(index) != len(doc['periods']):
            raise ValueError('Duplicate reporting date.')
        indexed.append(index)
    dates = sorted(set().union(*indexed))
    series = {day: inputs([index.get(day, {}) for index in indexed]) for day in dates}
    periods = []
    for day in dates:
        try:
            prior = day.replace(year=day.year-1)
        except ValueError:
            prior = day.replace(year=day.year-1, day=28)
        opening = prior if prior in indexed[0] else prior + timedelta(days=1)
        previous = series.get(prior, {}).copy()
        if opening != prior and opening in indexed[0] and opening not in indexed[1] and opening not in indexed[2]:
            opening_data = inputs([indexed[0][opening], {}, {}])
            previous.update({k:v for k,v in opening_data.items() if v is not None})
        else:
            opening = prior if prior in indexed[0] else None
        if opening and opening != prior:
            warnings.append(f'{day}: using {opening} as the opening balance sheet.')
        periods.append(dict(date=day.isoformat(), opening_date=opening.isoformat() if opening else None,
                            statements=[k for k, index in zip(('bs','pl','cf'), indexed) if day in index],
                            metrics=metrics(series[day], previous, entity, business)))
    return dict(version=1, entity_type=entity, nature_of_business=business, currency=docs[0]['currency'],
                warnings=warnings, periods=periods)
