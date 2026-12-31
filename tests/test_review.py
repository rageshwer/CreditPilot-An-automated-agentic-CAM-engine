"""Run from project root with python -m unittest discover -s tests."""
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from streamlit.testing.v1 import AppTest
from frontend.review_io import amount, load_raw, parse_date, ReviewPeriod, save
from frontend.review_rules import SECTIONS, SCHEMAS, evaluate

GOOD = {
    'bs': dict(share_capital='100', reserves_and_surplus='20', other_non_current_liabilities='10',
               property_plant_equipment='130', total_assets='999'),
    'pl': dict(revenue_from_operations='100', other_expenses='25', current_tax='10',
               deferred_tax='(2.50)', basic_and_diluted_eps='2.75', total_expenses='999'),
    'cf': dict(opening_cash_and_cash_equivalents='5', profit_before_tax_continuing_operations='10',
               purchase_of_fixed_assets='(2)', dividends_paid='-1', cash_in_hand='12',
               closing_cash_and_cash_equivalents='999'),
}
BAD = {'bs': {'share_capital': '1'}, 'pl': {'gross_sales': '100'}, 'cf': {'cash_in_hand': '0'}}
EXPECTED = {'bs': ('total_assets', 13000000), 'pl': ('profit_after_tax', 6750000),
            'cf': ('closing_cash_and_cash_equivalents', 1200000)}


def fixture(root, kind, *columns):
    path = root / 'artifacts/extracted_json' / f'{kind}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    periods = [dict(period_label=f'As at 31.03.{2017-i}', **col) for i, col in enumerate(columns)]
    path.write_text(json.dumps(dict(entity_name='Demo', currency='INR', unit='LAKHS', periods=periods)))
    return root / 'artifacts/verified_json' / f'{kind}.json'


class ReviewTests(unittest.TestCase):
    def test_fields(self):
        for kind, sections in SECTIONS.items():
            keys = [k for g in sections for k in g.keys + tuple(key for key, _ in g.totals)]
            self.assertEqual(len(set(keys)), len(keys))
            self.assertEqual(set(SCHEMAS[kind][1].model_fields) - set(keys), {'period_label', 'additional_lines'})

    def test_conversion(self):
        self.assertEqual(amount('(1,23,456.70)'), Decimal('-123456.70'))
        self.assertEqual(amount('- 3.10'), Decimal('-3.10'))
        self.assertEqual(amount('—'), 0)
        self.assertIsNone(amount(''))
        for malformed in ['1,2', 'E (2.15)', 'NaN', '1.2.3']:
            with self.assertRaises(ValueError):
                amount(malformed)
        self.assertEqual(parse_date('31st March 2017'), date(2017, 3, 31))
        self.assertIsNone(parse_date('31.02.2024'))

    def test_locked_tolerance(self):
        for gap, failed in [('0.02', False), ('0.021', True)]:
            _, checks = evaluate('bs', dict(share_capital=Decimal(10), inventories=Decimal(10)+Decimal(gap)))
            self.assertEqual(any(checks.values()), failed)

    def test_direct_cash_flow(self):
        _, checks = evaluate('cf', dict(cash_received_from_customers=Decimal(6),
                                       cash_paid_to_employees=Decimal(-2), opening_cash_and_cash_equivalents=Decimal(0),
                                       bank_current_accounts=Decimal(4)))
        self.assertFalse(any(checks.values()))

    def test_cannot_save_failed_period(self):
        for kind in GOOD:
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                root = Path(directory)
                out = fixture(root, kind, GOOD[kind], GOOD[kind] | BAD[kind])
                out.parent.mkdir()
                out.write_bytes(b'keep')
                data, raw = load_raw(root, kind)
                rows = [ReviewPeriod(date=parse_date(p.period_label),
                                     entries={k: amount(getattr(p,k,None)) for g in SECTIONS[kind] for k in g.keys})
                        for p in raw.periods]
                with self.assertRaises(ValueError):
                    save(root, kind, data, b'keep', 'Demo', 'INR', 'LAKHS', rows)
                self.assertEqual(out.read_bytes(), b'keep')

    def test_streamlit_workflows(self):
        for kind, good in GOOD.items():
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                root = Path(directory)
                script = f"from frontend.review_app import render, Path\nrender('{kind}', Path({directory!r}))"
                out = fixture(root, kind, good, good | BAD[kind])
                app = AppTest.from_string(script).run(timeout=20)
                self.assertFalse(app.exception)
                self.assertTrue(app.button[0].disabled)
                self.assertFalse(out.exists())
                fixture(root, kind, good)
                app = AppTest.from_string(script).run(timeout=20)
                self.assertFalse(app.exception)
                self.assertFalse(app.button[0].disabled, app.error)
                app.button[0].click().run()
                self.assertFalse(app.exception)
                saved = json.loads(out.read_bytes())
                self.assertEqual(saved['unit'], 'UNITS')
                self.assertEqual(saved['currency'], 'INR')
                row = saved['periods'][0]
                self.assertEqual(row['date'], '2017-03-31')
                key, expected = EXPECTED[kind]
                self.assertEqual(row[key], expected)
                self.assertNotIn('additional_lines', row)
                if kind == 'pl':
                    self.assertEqual(row['basic_and_diluted_eps'], 2.75)

    def test_metadata_guard(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            out = fixture(root, 'bs', GOOD['bs'], GOOD['bs'])
            data, raw = load_raw(root, 'bs')
            entries = {k: amount(getattr(raw.periods[0], k, None)) for g in SECTIONS['bs'] for k in g.keys}
            row = ReviewPeriod(date=date(2017, 3, 31), entries=entries)
            prior = ReviewPeriod(date=date(2016, 3, 31), entries=entries)
            for currency, scale, periods in [('INR','LAKHS',[row, row]), ('XYZ','LAKHS',[row, prior]),
                                             ('INR',None,[row, prior]), ('INR','LAKHS',[row])]:
                with self.assertRaises(ValueError):
                    save(root, 'bs', data, None, 'Demo', currency, scale, periods)
                self.assertFalse(out.exists())

    def test_invalid_amounts_require_manual_correction(self):
        cases = [('pl', 'remeasurement_of_defined_benefit_plans', 'E (2.15)', '(2.15)'),
                 ('bs', 'share_capital', 'A 100', '100'),
                 ('cf', 'dividends_paid', 'X -1', '-1')]
        for kind, field, original, correction in cases:
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                root = Path(directory)
                fixture(root, kind, GOOD[kind] | {field: original}, GOOD[kind])
                script = f"from frontend.review_app import render, Path\nrender('{kind}', Path({directory!r}))"
                app = AppTest.from_string(script).run(timeout=20)
                self.assertFalse(app.exception)
                cell = next(x for x in app.text_input if x.key.endswith('_0_' + field))
                self.assertEqual(cell.value, original)
                self.assertTrue(app.button[0].disabled)
                self.assertTrue(any('.st-key-' + cell.key + ' input' in x.proto.body for x in app.get('html')))
                if kind == 'pl':
                    totals = {row[0]: row[1] for frame in app.dataframe
                              if frame.value.columns[0] == '🔒 Calculated'
                              for row in frame.value.itertuples(index=False, name=None)}
                    self.assertEqual(totals['Profit after tax'], '67.50')
                    self.assertEqual(totals['Total comprehensive income'], '🔴 Invalid component')
                cell.set_value(correction).run()
                self.assertFalse(app.exception)
                self.assertFalse(app.button[0].disabled, app.error)
                self.assertFalse(app.get('html'))
                app.text_input(key=cell.key).set_value('bad').run()
                self.assertTrue(app.button[0].disabled)
