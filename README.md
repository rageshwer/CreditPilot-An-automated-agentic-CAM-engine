# CreditPilot : A deterministic and agentic Credit Appraisal Memorandum underwriter engine.
This is an automated CAM engine platform that takes in SME financial documents and performs rigorous
series of steps to reach a decision about credit facilities given/to be given to an enterprise. A tool 
for credit officers to analyze, ascertain and decide the credit outcome for an enterprise under given
as well as stress conditions.

## Stage 1 : Statement parsing, normalization and validation

### Parsing (parsing/ dir)
    I take input the pdfs of BS, CF and PL statements and convert them into csv table that docling found and .md for 
    the LLM to find me the unit and currency of the statement. These 2 are stored inside artifacts/parsed df and md.
### Normalization (normalization/ dir)
    Here I normalize the dfs into the currency and units found by llm via md and store into artifacts/normalized_df
### Validation (validation/ dir)
    In here, I take the normalized df and extract the numbers into a pre defined sql schema. These numbers are then 
    validated via some checks and more required ratios are then calculated deterministically.
