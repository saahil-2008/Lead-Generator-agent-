from pydantic import Field,BaseModel
from typing import TypedDict,Annotated
import os
from serpapi import GoogleSearch
from langgraph.graph import START, END, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
import pandas as pd
import operator
from langgraph.graph.message import add_messages
from langchain_core.tools import tool

# structured final output
class PgLead(BaseModel):
    pg_name:str = Field(description="The name of the PG facing the problem")
    location: str =Field(description="Place or Locality of the PG")
    contact_num:str = Field(default=None,description="Contact number of the PG owner")
    contact_mail:str = Field(default=None, description="Mail id of the Pg owner")
    number_beds:int = Field (default=None,description="Number of beds the pg operated with")
    rating: float = Field(description="Average review rating")
    pain_points: str = Field(description="Specific service complaints found in reviews")
    automation_angle: str = Field(description="How software/AI automation fixes their specific issue")
    urgency_score: int = Field(description="1 to 10 score on how badly they need automation")

#state
class  AgentState(TypedDict):
    target_location:str
    messages: Annotated[list, add_messages]
    qualified_leads:Annotated[list[PgLead],operator.add]
    


#scarpper
def search(location:str, max_places:int =10, max_rating:float= 4.30):

    params={
        "engine":"google_maps",
        "q":f"Paying guest accomodation:{location}",
        "type":"search",
        "api_key": os.environ["SERPAPI_API_KEY"],
    }
    
    search=GoogleSearch(params)
    results=search.get_dict()
    local_results= results.get("local_results", [])

    lead=[]

    for place in local_results:

        data_id = place.get("data_id")
        rating= place.get("rating",0.0)
        reviews= fetch_reviews(data_id)

        if rating and rating<=max_rating and data_id:
            lead.append({
                "data_id": data_id,
                "pg_name": place.get("title", ""),
                "location": place.get("address", location),
                "contact_num": place.get("phone", ""),
                "reviews": reviews,
                "rating": rating,
                
            })
        if len(lead) >= max_places:
            break

    return lead

def  fetch_reviews(data_id:str, limit:int=10):
    
    params = {
        "engine": "google_maps_reviews",
        "data_id": data_id,
        "sort_by": "ratingLow",
        "hl": "en",
        "api_key": os.environ["SERPAPI_API_KEY"],
    }

    search=GoogleSearch(params)
    results=search.get_dict()
    reviews=results.get("reviews",[])

    review_texts = []
    for rev in reviews[:limit]:
        rating = rev.get("rating", "?")

        text = rev.get("snippet")
        if text:
            review_texts.append(f"[{rating}/5]: {text}")

    return review_texts



# creating the tool

@tool
def create_lead(location: str, max_rating: float = 4.3)-> list[dict]:
    """
    Fast 2-in-1 discovery tool: Searches Google Maps for PGs in a location, filters for those
    with rating <= max_rating, and automatically fetches their worst reviews in one go.
    Use this as the primary starting tool for bulk lead discovery in an area.

    Args:
        location: City or area to search in (e.g., "Bangalore").
        max_rating: Maximum rating to filter PGs (default 4.3).

    Returns:List of pgs with
                "data_id"
                "pg_name"
                "location"
                "contact_num"
                "reviews"
                "rating"

    """
    result=search(location,max_places=10, max_rating=max_rating)

    return result


class PgLeadBatch(BaseModel):
    leads:list[PgLead]=Field(description="List of pg leads")


tools = [create_lead]
llm=ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    temperature=0,
    api_key=os.environ["GOOGLE_API_KEY"]
)

llm_with_tools=llm.bind_tools(tools)
structured_llm=llm.with_structured_output(PgLeadBatch)

#building nodes
def research_agent_node(state:AgentState)-> dict:
    system_prompt=SystemMessage(
        content=(
            "You are an autonomous lead-generation researcher for PG accommodations. "
            "Use your tools to find underperforming PGs in the target location and inspect their reviews. "
            "Once you have finished calling tools, reply ONLY with: 'Research complete.' "
        )
    )

    messages=state.get("messages",[])

    if not messages:
        messages=[HumanMessage(content=f"Find all underperforming PGs in {state['target_location']}")]

    response=llm_with_tools.invoke([system_prompt]+messages)
    return {"messages":[response]}


def extract_leads(state:AgentState)->dict:
    extraction_prompt=HumanMessage(
        content=(
            "Extract all PGs from the tool results above that have real operational complaints "
            "into the PgLead schema. Do NOT guess or invent contact_mail or number_beds if not found."
        )
    )

    batch:PgLeadBatch =structured_llm.invoke(state["messages"]+[extraction_prompt])

    

    if batch.leads:
        df = pd.DataFrame([lead.model_dump() for lead in batch.leads])
        df.to_excel("pg_leads.xlsx", index=False)

    return {"qualified_leads": batch.leads}


#building the agent

builder=StateGraph(AgentState)

builder.add_node("research_agent",research_agent_node)
builder.add_node("tools", ToolNode(tools))
builder.add_node("extract_and_export", extract_leads)

#connecting edges
builder.add_edge(START,"research_agent")
builder.add_conditional_edges(
    "research_agent",
    tools_condition,
    {
        "tools":"tools",
        "__end__":"extract_and_export"
    }
)
builder.add_edge("tools", "research_agent")
builder.add_edge("extract_and_export", END)

graph = builder.compile()

result = graph.invoke({"target_location": "Ghatkopar, Mumbai"})
print(f"Done! Found {len(result['qualified_leads'])} leads.")