import logging
import sys
import os

from langchain_core.output_parsers import StrOutputParser
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from mcp.server.fastmcp import FastMCP
from src.utils.get_llm import get_llm

DB_CHROMA_PATH = os.path.join(os.path.dirname(__file__), '..', 'vector_stores', 'db_chroma_transcripts')
EMBEDDINGS_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
print(DB_CHROMA_PATH)

# Initialize MCP and LLM
mcp = FastMCP(
    "TranscriptMCP",
    "A tool for cleaning and summarizing transcript data.",
)
llm = get_llm()

def get_retriever():
    """
    after texts are ingested in vectordb, get it as a retriever
    :return:
    """
    logging.info("Getting retriever")
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDINGS_MODEL)
    vectordb = Chroma(persist_directory=DB_CHROMA_PATH, embedding_function=embeddings)
    logging.info(f"Retrieving: {vectordb}")
    return vectordb

def get_transcript_context(question):
    """
    Get the transcript context from the vector DB.
    """
    vectordb = get_retriever()
    logging.info("WE ARE HEREEEE")
    #retriever = vectordb.as_retriever(search_kwargs={"k": 16})
    context = vectordb.similarity_search_with_relevance_scores(question, k=16)
    logging.info("GOT CONTEXT FROM DB")
    return context

class TranscriptSummary(BaseModel):
    """Data model for a transcript summary."""
    summary: str = Field(
        ..., description="A summary of the transcript."
    )

@mcp.tool()
async def get_text_from_transcript(
    question: str,
) -> TranscriptSummary:
    """
    Generates a summary of the transcript using an LLM.

    Args:
        context: The transcript to generate a summary from.
        question: The question to generate a summary from.

    Returns:
        A summary of the transcript.
    """
    logging.info(
        f"Generating a summary of the transcript using LLM..."
    )
    context = get_transcript_context(question)
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are an intelligent assistant tasked with cleaning and extracting relevant information from meeting transcripts,",
                "Your goals:",
                "Remove all noise and irrelevant content, including:",
                "Greetings, farewells, and pleasantries (e.g., “Good morning”, “See you tomorrow”)",
                "Screen sharing announcements (e.g., “Let me share my screen”, “Switching screens now”)",
                "Break-time or transition messages (e.g., “Let’s take a quick break”, “We’ll start in 5 minutes”)",
                "Timestamps or session markers (e.g., [00:01:23], (12:30 PM))",
                "Small talk, chit-chat, and non-substantive comments",
                "Speaker names, user mentions, or role identifiers (e.g., “John:”, “Facilitator:”, “@Mike”)",
                "Retain only the meaningful and relevant content, such as:",
                "Key discussion points, insights, decisions, and action items",
                "Explanations, answers, or discussions related to the topic of interest",
                "Your output should be concise, coherent, and focused only on the topic from the query specified below. You should not include any information from oin your output.",
                "Important Instructions:",
                "Only use the information provided in the transcript context below.",
                "Do not use any outside knowledge or assumptions, even if the topic is familiar.",
                "If the context does not contain enough information, respond with: \"The context does not contain sufficient information to answer the question.\"",
            ),
            ("human", 
                f"Query: {question}",
                "Transcript Context:",
                f"{context}",
                "Return: A cleaned and relevant summary of the topic from the query.",
            ),
        ]
    )

    chain = prompt | llm | StrOutputParser()

    try:
        # Invoke the chain with the provided content
        result = await chain.ainvoke(
            {"question": question}
        )
        logging.info(f"Successfully generated a summary: {result}")
        return result
    except Exception as e:
        logging.error(f"Error generating a summary with LLM: {e}")
        return []


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="stdio")