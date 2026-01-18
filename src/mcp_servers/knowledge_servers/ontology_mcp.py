import logging
from pydantic import BaseModel, Field
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from mcp.server.fastmcp import FastMCP
from src.utils.get_llm import get_llm
from typing import List

# Initialize MCP and LLM
mcp = FastMCP(
    "OntologyMCP",
    "A tool for finding prerequisite concepts that need to be learned before a given concept.",
)
llm = get_llm()

class Concept(BaseModel):
    """Data model for a single concept in the ontology."""
    name: str = Field(..., description="The name of the concept")
    description: str = Field(..., description="A detailed description of the concept")
    prerequisites: List[str] = Field(default_factory=list, description="List of prerequisite concepts or chapters")

@mcp.tool()
async def get_prerequisites(concept_name: str,) -> List[str]:
    """
    Returns a list of prerequisite concepts that should be learned before the given concept.
    """
    logging.info(f"Finding prerequisites for concept: {concept_name}")

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are an expert in knowledge organization and curriculum planning. "
            "Your task is to identify the prerequisite concepts that should be learned "
            "before studying the given concept.\n"
            "IMPORTANT: Your response must be ONLY a JSON array of strings. "
            "Example format: [\"prerequisite1\", \"prerequisite2\"]\n"
            "Keep the list focused and essential - include only the most important prerequisites."
        ),
        (
            "human", 
            f"List the prerequisites for {concept_name} as a JSON array of strings."
        )
    ])

    chain = prompt | llm | StrOutputParser()

    try:
        raw_response = await chain.ainvoke({"concept_name": concept_name})

        # Parse the JSON array from the response
        import json
        prerequisites = json.loads(raw_response)
        if isinstance(prerequisites, list):
            return [str(p) for p in prerequisites]
        return []
    except Exception as e:
        logging.error(f"Error finding prerequisites: {e}")
        return []

if __name__ == "__main__":
    logging.basicConfig(level=logging.ERROR)
    mcp.run(transport="stdio")