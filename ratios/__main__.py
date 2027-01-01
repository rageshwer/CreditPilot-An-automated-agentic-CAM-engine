import json
from pathlib import Path
from decimal import Decimal as D
from .engine import analyze, BUSINESSES

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Preview verified files without submitting or changing them.')
    parser.add_argument('folder', type=Path)
    parser.add_argument('entity')
    parser.add_argument('business', choices=BUSINESSES)
    args = parser.parse_args()
    docs = {key: json.loads((args.folder / f'{key}.json').read_bytes(), parse_float=D)
            for key in ('bs', 'pl', 'cf')}
    print(json.dumps(analyze(docs, args.entity, args.business), indent=2))
