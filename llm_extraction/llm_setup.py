'''
This module is responsible for setting up the LLM client and defining the function to extract statement context and 
respective period columns from the provided Markdown content. It uses the Groq client to interact with multiple LLM models 
for extracting structured data. The function attempts to extract the required information
from Markdown content using multiple models. It handles rate limiting by trying different models in case of a limit hit.

The main script which executes the extraction will submit the sys_prompt, schema and .md for each financial statement to this 
module and get the structured output in the form of a specific pydantic schema according the financial statement.
'''

#===============================================================================================================================
# Importing Libraries
#===============================================================================================================================
import random
from dotenv import load_dotenv
from groq import Groq, RateLimitError, BadRequestError, APIError

load_dotenv()

#===============================================================================================================================
# LLM client setup and model definitions
#===============================================================================================================================

client = Groq()


def make_strict_json_schema(schema: dict) -> dict:
    '''This function modifies the provided JSON schema to enforce strict validation by setting "additionalProperties"
    to False and ensuring that all properties are required. It recursively processes nested schemas to apply the same rules.'''
    
    if isinstance(schema, dict):
        if "properties" in schema and isinstance(schema["properties"], dict):
            # Review metadata is local and is not a supported strict JSON Schema keyword.
            for prop in schema["properties"].values():
                if isinstance(prop, dict):
                    prop.pop("parent", None)
            schema["additionalProperties"] = False
            schema["required"] = list(schema["properties"].keys())
        elif schema.get("type") == "object":
            schema["additionalProperties"] = False

        for value in schema.values():
            make_strict_json_schema(value)
    elif isinstance(schema, list):
        for item in schema:
            make_strict_json_schema(item)
    return schema


def call_llm(mkd, sys_prompt, schema):
    '''
    This method shuffles the above 3 model names and then goes in a loop trying each model and returning the 
    required output. Report the reason each model failed if all attempts fail.
    '''
    models = ['openai/gpt-oss-120b', 'openai/gpt-oss-20b', 'qwen/qwen3.8-27b']
    models_try = random.sample(models, len(models))
    strict_schema = make_strict_json_schema(schema.model_json_schema())
    schema_name = schema.__name__.lower()

    failures = []
    for model in models_try:
        try:
            print(f'Trying model {model}..')
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {'role': 'system', 'content': sys_prompt},
                    {'role': 'user', 'content': mkd},
                ],
                response_format={
                    'type': 'json_schema',
                    'json_schema': {
                        'name': schema_name,
                        'strict': True,
                        'schema': strict_schema,
                    },
                },
                max_completion_tokens=8192,
                temperature=0,
            )
            raw_json = response.choices[0].message.content
            return schema.model_validate_json(raw_json)

        except RateLimitError:
            failures.append(f"{model} rate limited")
            print(f'Rate limit hit on model {model}. Trying next..')

        except BadRequestError as e:
            body = getattr(e, 'body', None) or {}
            err = body.get('error', body) if isinstance(body, dict) else {}
            if not isinstance(err, dict):
                raise
            if err.get('code') == 'json_validate_failed':
                detail = str(err.get('message') or 'No validation detail returned')[:600]
                failures.append(f"{model} json_validate_failed ({detail})")
                print(f'JSON validation failed on model {model}. Trying next..')
            else:
                raise
        except APIError as e:
            if getattr(e, 'status_code', None) and e.status_code >= 500:
                failures.append(f"{model} HTTP {e.status_code}")
                print(f'Server error ({e.status_code}) on model {model}. Trying next..')
            else:
                raise

    raise RuntimeError("All extraction attempts failed.\n" + "\n".join(failures))