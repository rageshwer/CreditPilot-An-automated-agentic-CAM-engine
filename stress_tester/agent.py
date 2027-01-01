'''
This is the langgraph orchestration of stress testing agent. The tools and prompts
are kept in separate script within this dir. This agent will look at the verified 
jsons and ratios and autonomously decides the workflow.
'''
#==================================================================================
# Importing libraries
#==================================================================================
from shared.agents.llm import get_llm,Limits
from pathlib import Path
from langgraph.graph import StateGraph,START,END,add_messages
from pydantic import BaseModel
from typing import Annotated
#==================================================================================
# Setting up paths and initial config
#==================================================================================
ROOT = Path().resolve().resolve()
jsons = ROOT / "artifacts" / "verified_jsons"
limits = Limits()

#==================================================================================
# Graph State
#==================================================================================
class StressTesterState(BaseModel):
    messages : Annotated[list,add_messages]



#==================================================================================
# Importing libraries
#==================================================================================





#==================================================================================
# Importing libraries
#==================================================================================






#==================================================================================
# Importing libraries
#==================================================================================
