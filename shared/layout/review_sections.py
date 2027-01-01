from shared.schemas.bs_schema import BalanceSheetPeriodRaw
from shared.schemas.cf_schema import CashFlowPeriodRaw
from shared.schemas.pl_schema import ProfitLossPeriodRaw
from shared.layout.review_layout import LAYOUT
from dataclasses import dataclass

SCHEMAS = {'bs': BalanceSheetPeriodRaw, 'cf': CashFlowPeriodRaw, 'pl': ProfitLossPeriodRaw}

@dataclass(frozen=True)
class Section:
    label: str
    keys: tuple[str, ...]
    children: dict[str, list[str]]
    totals: tuple[tuple[str, str], ...]
    hint: str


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
        parents_in_group = [group.reference] if group.reference else group.formulas
        rows = {name: children[name] for name in parents_in_group if children[name]}
        sections.append(Section(group.label, tuple(keys), rows, tuple(formulas), group.hint))
    return tuple(sections)


SECTIONS = {kind: build_sections(kind, model) for kind, model in SCHEMAS.items()}