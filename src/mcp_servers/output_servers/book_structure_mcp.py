import logging
from typing import List
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
import json
from pathlib import Path

# Initialize MCP
mcp = FastMCP(
    "BookStructureMCP",
    "A tool for managing and organizing the book's structure and content.",
)

class BookStructure(BaseModel):
    """Data model for the book structure."""
    title: str = Field(..., description="The title of the book")
    chapters: List[str] = Field(..., description="List of chapter titles")

@mcp.tool()
async def get_book_structure(book_title: str) -> BookStructure:
    """
    Gets the book structure with chapters from chapter_names.json.
    """
    logging.info(f"Getting book structure for: {book_title}")

    try:
        # Read chapter names from JSON file
        json_path = Path(__file__).resolve().parents[3] / "dataset" / "chapter_names.json"
            
        with open(json_path, 'r') as f:
            chapter_data = json.load(f)
            
        # Get chapter titles (keys from the JSON)
        chapters = list(chapter_data.keys())
        
        return BookStructure(
            title=book_title,
            chapters=chapters
        )
    except Exception as e:
        logging.error(f"Error getting book structure: {e}")
        return BookStructure(
            title=book_title,
            chapters=[]
        )

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="stdio")