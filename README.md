# CreditPilot : A deterministic and agentic Credit Appraisal Memorandum underwriter engine.
This is an automated CAM engine platform that takes in SME financial documents and performs rigorous
series of steps to reach a decision about credit facilities given/to be given to an enterprise. A tool 
for credit officers to analyze, ascertain and decide the credit outcome for an enterprise under given
as well as stress conditions.

## Stage 1 : Statement parsing, normalization and validation

### Parsing (parsing/ dir)
    I take input the pdfs of BS, CF and PL statements and convert them into csv table that docling found and .md for 
    the LLM to find me the unit and currency of the statement. These 2 are stored inside artifacts/parsed df and md.
### Extraction (extraction/ dir)
    In here the markdowns and tables (csv) are given to LLM to find the statement context (currency, scale and periods)
    and financial statements fields to be returned as structured output using pydantic schema.
    The LLM extracts these outputs by copying raw values given to it in the .md allowing 0 LLM numerical hallucination.
    On top of that these values are then shown to a human to rectify any mistake done by LLM and proceed to next step.