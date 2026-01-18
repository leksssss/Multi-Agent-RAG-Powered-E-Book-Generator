# # === Imports ===
# import asyncio
# import json
# import logging
# import os
# from pathlib import Path
# from typing import List, Dict, Union, Sequence, Literal
#
# from pydantic import BaseModel, Field
# from langchain_core.messages import HumanMessage, AIMessage
# from langchain_core.prompts import ChatPromptTemplate
# from langchain_core.output_parsers import StrOutputParser
# from langchain.tools import BaseTool
# from langgraph.graph import StateGraph, END
# from langchain_mcp_adapters.client import MultiServerMCPClient
# from code.utils.get_llm import get_llm
#
# # === Models ===
# class ChapterOutline(BaseModel):
#     title: str
#     sections: List[str]
#     prerequisites: List[str] = Field(default_factory=list)
#
# class ChapterQuiz(BaseModel):
#     questions: List[str]
#
# class AgentState(BaseModel):
#     messages: Sequence[Union[HumanMessage, AIMessage]] = []
#     book_title: str
#     chapters: List[str] = []
#     current_chapter: Union[str, None] = None
#     outlines: Dict[str, ChapterOutline] = {}
#     quizzes: Dict[str, ChapterQuiz] = {}
#     tools: Dict[str, List[BaseTool]] = {}
#     status: str = "starting"
#     next_action: Literal["plan", "outline", "quiz", "done"] = "plan"
#
# # === MCP Clients ===
# def get_mcp_clients(workspace_root: Path):
#     server_configs = {
#         "book_structure": workspace_root / "code/mcp_servers/output_servers/book_structure_mcp.py",
#         "slide_deck_titles": workspace_root / "code/mcp_servers/input_servers/slide_deck_titles_mcp.py",
#         "ontology": workspace_root / "code/mcp_servers/knowledge_servers/ontology_mcp.py",
#     }
#     clients = {}
#     for name, path in server_configs.items():
#         clients[name] = MultiServerMCPClient({
#             name: {
#                 "command": "python3",
#                 "args": [str(path)],
#                 "transport": "stdio",
#                 "env": {**os.environ, "PYTHONPATH": str(workspace_root)}
#             }
#         })
#     return clients
#
# # === Tool Nodes ===
# async def get_slide_titles(chapter: str, tools: List[BaseTool]) -> List[str]:
#     try:
#         if not tools:
#             logging.error("No slide deck titles tool available")
#             return [f"Overview of {chapter}", "Key Concepts", "Applications", "Summary"]
#
#         tool = tools[0]
#         result = await tool.ainvoke({"chapter_name": chapter})
#
#         # Handle both string and dict responses
#         if isinstance(result, str):
#             try:
#                 titles = json.loads(result).get("titles", [])
#             except json.JSONDecodeError:
#                 logging.error(f"Failed to parse JSON response: {result}")
#                 titles = []
#         else:
#             titles = result.get("titles", [])
#
#         # Return default titles if none were found
#         if not titles:
#             logging.warning(f"No titles found for chapter {chapter}, using defaults")
#             return [f"Overview of {chapter}", "Key Concepts", "Applications", "Summary"]
#
#         return titles
#
#     except Exception as e:
#         logging.error(f"Failed to get slide titles for chapter '{chapter}': {str(e)}")
#         return [f"Overview of {chapter}", "Key Concepts", "Applications", "Summary"]
#
# async def get_prerequisites(chapter: str, tools: List[BaseTool]) -> List[str]:
#     try:
#         tool = tools[0]
#         return await tool.ainvoke({"concept_name": chapter})
#     except Exception as e:
#         logging.warning(f"Ontology error for {chapter}: {e}")
#         return []
#
# # === Chapter Architect Agent ===
# llm = get_llm()
#
# async def condense_sections(slides: List[str]) -> List[str]:
#     prompt = ChatPromptTemplate.from_messages([
#         ("system", "You are an expert in structuring educational content. Output only a JSON array of 5-6 high-level section titles."),
#         ("human", f"Condense these slide titles: {slides}")
#     ])
#     chain = prompt | llm | StrOutputParser()
#     try:
#         out = await chain.ainvoke({})
#         return json.loads(out)
#     except Exception as e:
#         logging.warning(f"Condense sections failed: {e}")
#         return ["Introduction"]
#
# async def chapter_architect(state: AgentState) -> AgentState:
#     chapter = state.current_chapter
#     slides = await get_slide_titles(chapter, state.tools["slide_deck_titles"])
#     prereqs = await get_prerequisites(chapter, state.tools["ontology"])
#     sections = await condense_sections(slides) if slides else ["Introduction"]
#
#     outline = ChapterOutline(title=chapter, sections=sections, prerequisites=prereqs)
#     state.outlines[chapter] = outline
#     state.next_action = "quiz"
#     return state
#
# # === Quiz Master Agent ===
# async def quiz_master(state: AgentState) -> AgentState:
#     outline = state.outlines[state.current_chapter]
#     prompt = ChatPromptTemplate.from_messages([
#         ("system", "You are a quiz creator. Create 5 quiz questions from the following outline."),
#         ("human", f"Outline: {outline.model_dump_json()}")
#     ])
#     chain = prompt | llm | StrOutputParser()
#     try:
#         out = await chain.ainvoke({})
#         questions = json.loads(out)
#     except Exception as e:
#         logging.warning(f"Quiz creation failed: {e}")
#         questions = ["What is the main topic of this chapter?"]
#
#     state.quizzes[state.current_chapter] = ChapterQuiz(questions=questions)
#     state.next_action = "plan"
#     return state
#
# # === Book Structure Node ===
# async def get_book_structure(state: AgentState) -> AgentState:
#     tool = state.tools["book_structure"][0]
#     result = await tool.ainvoke({"book_title": state.book_title})
#     chapters = json.loads(result).get("chapters", [])
#     state.chapters = chapters
#     state.current_chapter = chapters[0] if chapters else None
#     state.status = "got_structure"
#     return state
#
# # === Planner Node ===
# async def planner(state: AgentState) -> AgentState:
#     idx = state.chapters.index(state.current_chapter)
#     if state.next_action == "plan":
#         if idx < len(state.chapters):
#             state.next_action = "outline"
#         else:
#             state.next_action = "done"
#     elif state.next_action == "quiz":
#         if idx + 1 < len(state.chapters):
#             state.current_chapter = state.chapters[idx + 1]
#             state.next_action = "outline"
#         else:
#             state.next_action = "done"
#     return state
#
# # === Initialization Node ===
# async def initialize_state(state: AgentState) -> AgentState:
#     try:
#         root = Path(__file__).resolve().parents[2]
#         clients = get_mcp_clients(root)
#         tools = {k: await v.get_tools() for k, v in clients.items()}
#         state.tools = tools
#         return state
#     except Exception as e:
#         logging.error(f"Init failed: {e}")
#         state.status = "error"
#         return state
#
# # === Finalize Node ===
# async def finalize_book(state: AgentState) -> AgentState:
#     state.status = "completed"
#     return state
#
# # === LangGraph Definition ===
# graph = StateGraph(AgentState)
# graph.add_node("initialize", initialize_state)
# graph.add_node("get_book_structure", get_book_structure)
# graph.add_node("planner", planner)
# graph.add_node("chapter_architect", chapter_architect)
# graph.add_node("quiz_master", quiz_master)
# graph.add_node("finalize", finalize_book)
#
# # Edges
# graph.add_edge("initialize", "get_book_structure")
# graph.add_edge("get_book_structure", "planner")
# graph.add_conditional_edges("planner", {
#     "outline": chapter_architect,
#     "quiz": quiz_master,
#     "done": finalize_book
# })
# graph.add_edge("chapter_architect", "planner")
# graph.add_edge("quiz_master", "planner")
# graph.set_entry_point("initialize")
# app = graph.compile()
#
# # === Runner ===
# async def run(book_title: str):
#     initial_state = AgentState(
#         book_title=book_title,
#         messages=[]
#     )
#     final_state = await app.ainvoke(initial_state)
#     return {
#         "outlines": {k: v.model_dump() for k, v in final_state.outlines.items()},
#         "quizzes": {k: v.model_dump() for k, v in final_state.quizzes.items()}
#     }
#
# # === Main ===
# if __name__ == "__main__":
#     logging.basicConfig(level=logging.INFO)
#     asyncio.run(run("My AI Textbook"))
