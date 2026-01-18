import asyncio
import os
import sys
from pathlib import Path
from langchain_mcp_adapters.client import MultiServerMCPClient
import json

async def main():
    # Get project root and server paths
    project_root = Path(__file__).resolve().parents[2]
    ontology_server_path = project_root / "code" / "mcp_servers" / "knowledge_servers" / "ontology_mcp.py"
    book_structure_server_path = project_root / "code" / "mcp_servers" / "output_servers" / "book_structure_mcp.py"

    # Initialize the clients
    client = MultiServerMCPClient({
        "ontology": {
            "command": sys.executable,
            "args": [str(ontology_server_path)],
            "transport": "stdio",
            "env": {
                "PYTHONPATH": str(project_root),
                **os.environ,
            }
        },
        "book_structure": {
            "command": sys.executable,
            "args": [str(book_structure_server_path)],
            "transport": "stdio",
            "env": {
                "PYTHONPATH": str(project_root),
                **os.environ,
            }
        }
    })

    # Get tools from both servers
    tools = await client.get_tools()
    tool_dict = {tool.name: tool for tool in tools}
    get_book_structure = tool_dict["get_book_structure"]
    create_chapter_outline = tool_dict["create_chapter_outline"]

    # Get book structure
    print("\nGetting book structure for GenAI Course...")
    book_structure = await get_book_structure.ainvoke({"book_title": "GenAI Course"})
    
    # Parse the response if it's a string
    if isinstance(book_structure, str):
        book_structure = json.loads(book_structure)
    
    print("\n=== Book Structure ===")
    print(f"Book Title: {book_structure['title']}")
    print("\nChapters:")
    for chapter in book_structure['chapters']:
        print(f"  - {chapter}")
    print("=" * 20)

    # Get detailed outline for each chapter
    print("\nDetailed Chapter Outlines:")
    print("=" * 50)
    
    for chapter in book_structure['chapters']:
        print(f"\nChapter: {chapter}")
        print("-" * 30)
        
        chapter_outline = await create_chapter_outline.ainvoke({"chapter_title": chapter})
        
        # Parse the response if it's a string
        if isinstance(chapter_outline, str):
            chapter_outline = json.loads(chapter_outline)
        
        print("Sections:")
        for section in chapter_outline['sections']:
            print(f"  - {section}")
            
        print("\nPrerequisites:")
        if chapter_outline['prerequisites']:
            for prereq in chapter_outline['prerequisites']:
                print(f"  - {prereq}")
        else:
            print("No prerequisites")
        
        print("-" * 30)

if __name__ == "__main__":
    asyncio.run(main())
