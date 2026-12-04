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
    Here I normalize the period columns of the dfs into the currency and units found by llm via md and store into 
    artifacts/normalized_df. Because only the period columns hold the figures, rest are contents.
### Etraction (extraction/ dir)
    Here I use LLM and regex to find the figures in the normalized df and put into predefined SQL schema. Like find 
    the row in df that holds current liabilities and put into sql table row current_liabilities. This way, whatever 
    format and naming convention statement is uploaded, the sql table is universally named for validation and ratio
    calculation.
### Validation (validation/ dir)
    In here, I take the sql table, validate via some checks and more required ratios are then calculated deterministically.
    The validation is done in a way that proves the numbers entered in the db are exact and matches with formula checks.
    NOTE : The EPS(per share) row in PL need to be scaled back. So, I will store the PL multiplier and scale back the EPS.
    I know i am doing a simple step in complex way, but this keeps the normalizing script modular and simple.
