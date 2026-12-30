"""Parse source units and approve only complete, validated reviews."""
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, ConfigDict

from frontend.review_rules import EPS, SCHEMAS, SECTIONS, evaluate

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


class ReviewPeriod(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid', allow_inf_nan=False)
    date: date
    entries: dict[str, Decimal | None]


def amount(raw):
    if raw is None or not str(raw).strip():
        return None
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


def load_raw(root, kind):
    source = root / 'artifacts' / 'extracted_json' / f'{kind}.json'
    data = source.read_bytes()
    return data, SCHEMAS[kind][0].model_validate_json(data)


def json_number(value):
    if value is None:
        return None
    if value == value.to_integral_value():
        return int(value)
    result = float(value)
    if Decimal(str(result)) != value:
        raise ValueError('Amount exceeds safe fractional JSON precision')
    return result


def approve(kind, raw, name, currency, scale, periods):
    """Recheck every period on the save path. Never trust UI totals or a pass flag."""
    if not name.strip() or currency not in CURRENCIES or scale not in SCALES:
        raise ValueError('Enter the entity, currency and scale')
    if not periods or len(periods) != len(raw.periods) or len({p.date for p in periods}) != len(periods):
        raise ValueError('Each source column needs a distinct reporting date')
    output = dict(entity_name=name.strip(), entity_type=raw.entity_type, reporting_scope=raw.reporting_scope,
                  currency=currency, source_scale=scale, unit='UNITS', periods=[])
    keys = {key for section in SECTIONS[kind] for key in section.keys}
    for period in periods:
        if set(period.entries) != keys:
            raise ValueError('Unexpected or missing review fields')
        values, checks = evaluate(kind, period.entries)
        if any(checks.values()):
            raise ValueError(f'{period.date} has unresolved mandatory checks')
        row = {'date': period.date.isoformat()}
        for key, value in values.items():
            if value is not None and key not in EPS:
                value *= SCALES[scale]
            row[key] = json_number(value)
        output['periods'].append(row)
    return json.dumps(output, ensure_ascii=False, allow_nan=False, indent=4).encode()


def save(root, kind, original, previous, name, currency, scale, periods):
    current, raw = load_raw(root, kind)
    out = root / 'artifacts' / 'verified_json' / f'{kind}.json'
    if current != original or (out.read_bytes() if out.exists() else None) != previous:
        raise ValueError('Files changed during review. Reload the page before saving.')
    payload = approve(kind, raw, name, currency, scale, periods)
    out.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=out.parent, delete=False) as tmp:
        tmp.write(payload)
    Path(tmp.name).replace(out)
    return payload
