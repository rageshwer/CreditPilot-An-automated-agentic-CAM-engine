"""Extract a single statement and publish the JSON only after a successful model call."""
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def extract_statement(artifacts: Path, kind: str):
    from llm_extraction.bs_schema import BsStatementContext
    from llm_extraction.pl_schema import PlStatementContext
    from llm_extraction.cf_schema import CfStatementContext
    from llm_extraction.sys_prompts import bs_sys_prompt, pl_sys_prompt, cf_sys_prompt
    from llm_extraction.llm_setup import call_llm

    prompt, model = {
        'bs': (bs_sys_prompt, BsStatementContext),
        'pl': (pl_sys_prompt, PlStatementContext),
        'cf': (cf_sys_prompt, CfStatementContext),
    }[kind]
    markdown = (artifacts / 'parsed_md' / f'{kind}.md').read_text(encoding='utf-8')
    result = call_llm(markdown, prompt, model)
    target = artifacts / 'extracted_json'
    target.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target, delete=False) as file:
        file.write(result.model_dump_json(indent=4).encode())
    Path(file.name).replace(target / f'{kind}.json')


def extract_documents(artifacts: Path):
    """Explicit batch mode for callers outside the web workflow."""
    for kind in ('bs', 'pl', 'cf'):
        extract_statement(artifacts, kind)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['bs', 'pl', 'cf', 'all'])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    if args.kind == 'all':
        extract_documents(root / 'artifacts')
    else:
        extract_statement(root / 'artifacts', args.kind)
