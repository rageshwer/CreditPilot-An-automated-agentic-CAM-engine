"""Regression tests for schema-only additions to each statement."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from pydantic import Field, create_model
from streamlit.testing.v1 import AppTest

from frontend.review_rules import SCHEMAS, SECTIONS, build_sections


class ExtensionTests(TestCase):
    def test_unknown_parent_is_rejected(self):
        raw = create_model('BadParent', __base__=SCHEMAS['bs'][1],
                           sample=(str | None, Field(None, json_schema_extra={'parent': 'typo'})))
        with self.assertRaisesRegex(ValueError, 'sample.*typo'):
            build_sections('bs', raw)

    def test_new_amount_is_editable_checked_and_scaled(self):
        # Each BS/CF fixture reconciles only after the new amount is corrected to 5.
        cases = {
            'bs': ('non_current_liabilities', {'share_capital': '10', 'inventories': '15'},
                   {'total_non_current_liabilities': 5, 'total_liabilities': 5, 'total_equity_and_liabilities': 15}),
            'pl': ('operating_expenses', {'revenue_from_operations': '20', 'other_expenses': '1'},
                   {'operating_expenses': 6, 'total_expenses': 6, 'profit_after_tax': 14}),
            'cf': ('net_cash_from_investing_activities',
                   {'opening_cash_and_cash_equivalents': '10', 'cash_received_from_customers': '1', 'cash_in_hand': '16'},
                   {'net_cash_from_investing_activities': 5, 'closing_cash_and_cash_equivalents': 16}),
        }
        for kind, (parent, amounts, expected) in cases.items():
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                context, raw = SCHEMAS[kind]
                extended = create_model('ExtendedPeriod', __base__=raw,
                                        sample_charge=(str | None, Field(None, json_schema_extra={'parent': parent})))
                statement = create_model('ExtendedStatement', __base__=context, periods=(list[extended], ...))
                root = Path(directory)
                source = root / 'artifacts/extracted_json' / f'{kind}.json'
                source.parent.mkdir(parents=True)
                period = dict(amounts, period_label='31.03.2025', sample_charge='4.00')
                source.write_text(json.dumps(dict(entity_name='Demo', currency='INR', unit='LAKHS', periods=[period])))
                script = f"from frontend.review_app import render, Path\nrender('{kind}', Path({directory!r}))"
                with patch.dict(SCHEMAS, {kind: (statement, extended)}), \
                     patch.dict(SECTIONS, {kind: build_sections(kind, extended)}):
                    app = AppTest.from_string(script).run(timeout=20)
                    self.assertFalse(app.exception)
                    cell = next(x for x in app.text_input if x.key.endswith('_sample_charge'))
                    self.assertEqual(cell.value, '4.00')
                    if kind != 'pl':
                        self.assertTrue(app.button[0].disabled)
                    cell.set_value('invalid').run()
                    self.assertTrue(app.button[0].disabled)
                    app.text_input(key=cell.key).set_value('5').run()
                    self.assertFalse(app.button[0].disabled, app.error)
                    app.button[0].click().run()
                    self.assertFalse(app.exception)
                out = root / 'artifacts/verified_json' / f'{kind}.json'
                row = json.loads(out.read_bytes())['periods'][0]
                for key, value in dict(expected, sample_charge=5).items():
                    self.assertEqual(row[key], value * 100_000)
