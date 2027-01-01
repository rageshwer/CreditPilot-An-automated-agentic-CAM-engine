'''
This script initializes the reasoning llm to be called in all three agents. 
'''
from dotenv import load_dotenv
load_dotenv()
from langchain_groq.chat_models import ChatGroq

PARAMETERS = {
    'temperature' : 0,
    'max_completion_tokens':2048,
    'top_p' : 1,
    'reasoning_effort' : "medium",
    'stream' : True,
    'stop' : None
}

class Limits():
    '''
    This class holds the limits that will be given to each llm while tool calls.
    '''
    def __init__(self):
        self.max_retries = 1
        self.llm_calls = 10
        self.tool_calls = 7
        self.max_tokens = 10000
        self.time = 120


def get_llm():
    llm = ChatGroq(
        model = 'openai/gpt-oss-120b',
        **PARAMETERS
    )
    return llm