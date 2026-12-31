"""Convert a set of statements to Markdown, either from the API or the CLI."""
from pathlib import Path


def parse_documents(data: Path, artifacts: Path):
    if __package__:
        from .parsing_helper import convert_to_md
    else:
        from parsing_helper import convert_to_md
    target = artifacts / 'parsed_md'
    target.mkdir(parents=True, exist_ok=True)
    for kind in ('bs', 'pl', 'cf'):
        text = convert_to_md(data / f'{kind}.pdf')
        if not text.strip():
            raise ValueError(f'No readable content in {kind}')
        (target / f'{kind}.md').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    parse_documents(root / 'data', root / 'artifacts')
