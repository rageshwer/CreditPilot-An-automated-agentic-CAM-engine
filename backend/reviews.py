"""The server defines the entry form, parses cells and owns every approval decision."""
from datetime import date
from hashlib import sha256

from pydantic import BaseModel, ConfigDict

from .review_io import CURRENCIES, SCALES, ReviewPeriod, amount, approve, load_raw, parse_date
from .review_rules import SECTIONS, TOLERANCE, evaluate


class Column(BaseModel):
    model_config = ConfigDict(extra='forbid')
    date: date | None
    entries: dict[str, str]


class Form(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: str
    revision: str | None = None
    name: str
    currency: str
    scale: str | None
    periods: list[Column]


def prefill(raw):
    try:
        value = amount(raw)
        return '' if value is None else format(value, 'f')
    except ValueError:
        return raw


def fields(kind):
    return [key for section in SECTIONS[kind] for key in section.keys]


def describe(root, kind):
    data, raw = load_raw(root, kind)
    sections = [dict(label=s.label, hint=s.hint, keys=s.keys, totals=[k for k, _ in s.totals])
                for s in SECTIONS[kind]]
    form = Form(version=sha256(data).hexdigest(), name=raw.entity_name or '',
                currency=raw.currency or '', scale=raw.unit, periods=[
                    Column(date=parse_date(p.period_label),
                           entries={k: prefill(getattr(p, k, None)) for k in fields(kind)})
                    for p in raw.periods])
    return dict(raw=raw.model_dump(), sections=sections, scales=SCALES, tolerance=str(TOLERANCE),
                form=form.model_dump(mode='json'))


def validate(root, kind, form):
    data, raw = load_raw(root, kind)
    if sha256(data).hexdigest() != form.version:
        raise ValueError('The extraction changed. Reopen this review.')
    keys = set(fields(kind))
    if len(form.periods) != len(raw.periods) or any(set(p.entries) != keys for p in form.periods):
        raise ValueError('Unexpected periods or fields. Reopen this review.')
    errors = []
    if not form.name.strip():
        errors.append('Enter the entity name.')
    if form.currency not in CURRENCIES:
        errors.append('Enter an ISO currency code, for example INR.')
    if form.scale not in SCALES:
        errors.append('Choose a source scale.')
    dates = [p.date for p in form.periods]
    if None in dates or len(set(dates)) != len(dates):
        errors.append('Each column needs a distinct reporting date.')

    results, periods = [], []
    for column in form.periods:
        amounts, invalid = {}, {}
        for key, text in column.entries.items():
            try:
                amounts[key] = amount(text)
            except ValueError as exc:
                invalid[key] = str(exc)
        values, checks = evaluate(kind, amounts)
        blocked = set(invalid)
        totals = {}
        for group in SECTIONS[kind]:
            for key, formula in group.totals:
                if any(term.lstrip('-') in blocked for term in formula.split()):
                    blocked.add(key)
                    totals[key] = None
                else:
                    totals[key] = format(values[key], ',f')
        results.append(dict(invalid=invalid, totals=totals, checks=checks if not invalid else {}))
        if not invalid and not any(checks.values()) and column.date:
            periods.append(ReviewPeriod(date=column.date, entries=amounts))

    payload = None
    if not errors and len(periods) == len(form.periods):
        try:
            payload = approve(kind, raw, form.name, form.currency, form.scale, periods)
        except ValueError as exc:
            errors.append(str(exc))
    return dict(valid=payload is not None, errors=errors, columns=results), payload
