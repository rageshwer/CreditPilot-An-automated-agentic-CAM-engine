"""
This script executes the extraction of structured data from a all financial statements' markdown files
using a language model (LLM). It defines the input and output formats, invokes the LLM for extraction, 
and returns the structured data in a Pydantic model format. 
The extraction process involves reading the Balance Sheet markdown, sending it to the LLM for parsing, 
and receiving structured data that captures the `raw string values` for various financial statement line 
items across different reporting periods.
"""

#===============================================================================================================================
# Importing Libraries
#===============================================================================================================================
from pathlib import Path
from bs_schema import BsStatementContext
from sys_prompts import bs_sys_prompt
from llm_setup import call_llm

#===============================================================================================================================
# Setting up Paths
#===============================================================================================================================
ROOT = Path(__file__).resolve().parent.parent
output_dir = ROOT / "artifacts" / "extracted_json"
output_dir.mkdir(parents=True, exist_ok=True)

#===============================================================================================================================
# Balance Sheet Extraction Function
#===============================================================================================================================
bs_mkd = (ROOT/'artifacts/parsed_md/bs.md').read_text()

llm_bs_extraction = call_llm(bs_mkd, bs_sys_prompt, BsStatementContext)

(output_dir / "bs.json").write_text(
    llm_bs_extraction.model_dump_json(indent=4),
    encoding="utf-8"
)
print("Balance Sheet data extracted and stored in artifacts/extracted_json/bs.json")

#===============================================================================================================================
# Profit and Loss Statement Extraction Function
#===============================================================================================================================

#===============================================================================================================================
# Cash Flow Statement Extraction Function
#===============================================================================================================================