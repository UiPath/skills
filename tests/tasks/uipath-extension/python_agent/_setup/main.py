"""A local graph with no model or tenant calls."""

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field


class Message(BaseModel):
    text: str = Field(description="Message to echo.")


def echo(state: Message) -> dict[str, str]:
    return {"text": state.text}


builder = StateGraph(Message)
builder.add_node("echo", echo)
builder.add_edge(START, "echo")
builder.add_edge("echo", END)
graph = builder.compile()
