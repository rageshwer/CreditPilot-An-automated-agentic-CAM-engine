import json
from pathlib import Path
from decimal import Decimal
from .engine import analyze

ROOT = Path(__file__).resolve().parents[1]
VERIFIED_DIR = ROOT / "artifacts" / "verified_json"

if __name__ == "__main__":

    # Read verified financial statements
    docs = {}

    for key in ("bs", "pl", "cf"):
        path = VERIFIED_DIR / f"{key}.json"

        with open(path, "r", encoding="utf-8") as f:
            docs[key] = json.load(f, parse_float=Decimal)

    # Calculate ratios
    entity = docs["bs"]["entity_type"]
    business = docs["bs"]["business_type"]

    result = analyze(docs, entity, business)

    # Save ratios
    output_path = VERIFIED_DIR / "ratios.json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=4, ensure_ascii=False)

    print(f"Ratios saved to {output_path}")