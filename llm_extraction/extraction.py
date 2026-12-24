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
from bs_schema import StatementContext
from llm_setup import call_llm

#===============================================================================================================================
# Setting up Paths
#===============================================================================================================================
ROOT = Path(__file__).resolve().parent.parent

#===============================================================================================================================
# Balance Sheet Extraction Function
#===============================================================================================================================
bs_sys_prompt = '''You are a precise financial and tabular document parser.'''

bs_mkd = (ROOT/'artifacts/parsed_md/bs.md').read_text()

llm_bs_extraction = call_llm(bs_mkd, bs_sys_prompt, StatementContext)

print(llm_bs_extraction.model_dump_json(indent=4)) 