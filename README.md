# CreditPilot : A deterministic and agentic Credit Appraisal Memorandum underwriter engine.
This is an automated CAM engine platform that takes in SME financial documents and performs rigorous
series of steps to reach a decision about credit facilities given/to be given to an enterprise. A tool 
for credit officers to analyze, ascertain and decide the credit outcome for an enterprise under given
as well as stress conditions.

## Stage 1 : Statement parsing, normalization and validation

### Parsing (parsing/)
    I take as input the pdfs of BS, CF and PL statements from the frontend/get_docs.py streamlit page. Docling converts them into .md for 
    the LLM to extract the required fields as "original copied strings" from the .md file. The output is a strict pydantic schema that includes
    the general fields which will be required for future analysis. Stored inside artifacts/parsed_md.
### Extraction (extraction/)
    In here the markdowns are given to LLM to find the statement context (currency, scale, fields etc) and financial statements 
    fields to be returned as structured output using pydantic schema.
    The LLM extracts these outputs by copying raw values given to it in the .md allowing 0 LLM numerical hallucination.
    On top of that, these values are then shown to a human to rectify any mistake done by LLM via another streamlit page frontend/review_{statement_name}.
    After the approval, the verified json is stored in artifacts/verified_json/{name}.json ready for normalization.

## Stage 2 : Ratio calculation and storing

## Stage 3 : Agentic Workflow