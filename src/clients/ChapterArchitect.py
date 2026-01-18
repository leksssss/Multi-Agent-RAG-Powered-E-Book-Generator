import asyncio
import json
import logging
import os
from pathlib import Path
from typing import List, Dict
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_mcp_adapters.client import MultiServerMCPClient
from src.utils.get_llm import get_llm

llm = get_llm()

class ChapterOutline(BaseModel):
    """Data model for a chapter outline."""
    title: str = Field(..., description="The title of the chapter")
    sections: List[str] = Field(..., description="List of section titles in the chapter")
    prerequisites: List[str] = Field(default_factory=list, description="List of prerequisite concepts or chapters")

class ChapterArchitect:
    def __init__(self):
        """
        Initialize ChapterArchitect with MCP server configurations.
        """
        # Get workspace root path
        workspace_root = Path(__file__).resolve().parents[2]
        
        # Configure server paths and environments
        server_configs = {
            "book_structure": {
                "path": workspace_root / "src" / "mcp_servers" / "output_servers" / "book_structure_mcp.py",
                "env": {"PYTHONPATH": str(workspace_root)}
            },
            "slide_deck_titles": {
                "path": workspace_root / "src" / "mcp_servers" / "input_servers" / "slide_deck_titles_mcp.py",
                "env": {"PYTHONPATH": str(workspace_root)}
            },
            "ontology": {
                "path": workspace_root / "src" / "mcp_servers" / "knowledge_servers" / "ontology_mcp.py",
                "env": {"PYTHONPATH": str(workspace_root)}
            },
            "transcript": {
                "path": workspace_root / "src" / "mcp_servers" / "utility_servers" / "transcript_mcp.py",
                "env": {"PYTHONPATH": str(workspace_root)}
            }
        }

        # Initialize MCP clients
        self.clients = {
            name: MultiServerMCPClient({
                name: {
                    "command": "python3",
                    "args": [str(config["path"])],
                    "transport": "stdio",
                    "env": {
                        **os.environ,  # Include current environment
                        **config["env"],  # Add our custom PYTHONPATH
                    }
                }
            }) for name, config in server_configs.items()
        }

    async def condense_sections(self, sections: List[str]) -> List[str]:
        """Helper function to condense many slide titles into 5-6 meaningful section titles."""
        prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                "You are an expert in curriculum organization and content structuring. "
                "Your task is to analyze the given array of slide titles and condense them into 5-6 meaningful, "
                "high-level section titles that capture the main themes and progression of the content.\n"
                "IMPORTANT: Your response must be ONLY a JSON array of 5-6 strings. "
                "Example format: [\"Introduction to Topic\", \"Core Concepts\", \"Advanced Applications\"]\n"
                "Make the titles clear, concise, and representative of the content progression."
            ),
            (
                "human",
                f"Condense these slide titles into 5-6 meaningful section titles:\n{sections}"
            )
        ])

        chain = prompt | llm | StrOutputParser()

        try:
            raw_response = await chain.ainvoke({"sections": sections})
            condensed_sections = json.loads(raw_response)
            return [str(s) for s in condensed_sections]
        except Exception as e:
            logging.error(f"Error condensing sections: {e}")
            return []


    async def get_prerequisites(self, chapter_title: str, tool) -> List[str]:
        """Get prerequisites for a chapter from the ontology."""
        try:
            result = await tool.ainvoke({"concept_name": chapter_title})
            return result if isinstance(result, list) else []
        except Exception as e:
            logging.warning(f"Failed to fetch prerequisites for {chapter_title}: {e}")
            return []

    async def get_transcripts(self, context: str, tool) -> str:
        """Answers the query based on the transcripts"""
        try:
            result = await tool.ainvoke({"question": context})
            logging.info(f"Transcript Output: {result}")
            return result
        except Exception as e:
            logging.warning(f"Failed to fetch transcipt data for {context}: {e}")
            return ""

    async def get_slide_titles(self, chapter_title: str, tool) -> List[str]:
        """Get slide titles for a chapter from the slide deck titles MCP."""
        try:
            result = await tool.ainvoke({"chapter_name": chapter_title})
            titles = json.loads(result)
            return titles.get("titles", [])
        except Exception as e:
            logging.warning(f"Failed to get slide titles for {chapter_title}: {e}")
            return []

    async def create_chapter_outline(self, chapter_title: str, slide_deck_tools, ontology_tools) -> ChapterOutline:
        """Create a detailed outline for a chapter including sections and prerequisites."""
        logging.info(f"Creating outline for chapter: {chapter_title}")

        # Get slide titles
        extract_titles_tool = slide_deck_tools[0]
        slide_titles = await self.get_slide_titles(chapter_title, extract_titles_tool)

        # Condense sections
        if slide_titles:
            sections = await self.condense_sections(slide_titles)
        else:
            sections = ["Introduction"]  # Fallback if no slides found

        logging.info(f"Final sections for {chapter_title}: {sections}")

        # Get prerequisites
        get_prereqs_tool = ontology_tools[0]
        prerequisites = await self.get_prerequisites(chapter_title, get_prereqs_tool)

        return ChapterOutline(
            title=chapter_title,
            sections=sections,
            prerequisites=prerequisites
        )

    async def run(self, book_title: str) -> Dict[str, ChapterOutline]:
        """
        Run the ChapterArchitect to create outlines for all chapters in the book.
        
        Args:
            book_title: The title of the book to process
            
        Returns:
            Dictionary mapping chapter titles to their outlines
        """
        logging.info(f"Running ChapterArchitect for: {book_title}")

        try:
            # Get tools from MCPs
            book_tools = await self.clients["book_structure"].get_tools()
            slide_deck_tools = await self.clients["slide_deck_titles"].get_tools()
            ontology_tools = await self.clients["ontology"].get_tools()
            transcript_tools = await self.clients["transcript"].get_tools()

            # Get book structure
            get_structure_tool = next(t for t in book_tools if t.name == "get_book_structure")
            book_structure = await get_structure_tool.ainvoke({"book_title": book_title})
            
            # Parse the response - it should be a BookStructure model with title and chapters
            if isinstance(book_structure, str):
                book_structure = json.loads(book_structure)
            
            chapter_titles = book_structure.get("chapters", [])

            # Process each chapter
            outlines = {}
            for chapter in chapter_titles:
                outline = await self.create_chapter_outline(chapter, slide_deck_tools, ontology_tools)
                outlines[chapter] = outline.model_dump()
                break

            content_dict = []
            # Add transcripts to chapters
            for chapter in chapter_titles:
                content = await self.get_transcripts(chapter, transcript_tools[0])
                content_dict.append(content)
                logging.info(f"Chapter {chapter}: {content}")
                break

            return outlines
            
        except Exception as e:
            logging.error(f"Error running ChapterArchitect: {e}")
            return {}


if __name__ == "__main__":
    async def main():
        logging.basicConfig(level=logging.INFO)
        agent = ChapterArchitect()
        outlines = await agent.run("My AI Textbook")
        print(json.dumps(outlines, indent=2))

    asyncio.run(main())
