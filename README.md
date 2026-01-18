# Multi-Agent Book Generation System

This project is a multi-agent system designed to autonomously author a structured, high-quality technical book from slide decks and lecture transcripts. It uses the Model Context Protocol (MCP) for agent communication and is orchestrated by Langgraph.

## Project Structure

The project is organized into the following directories:

- `code/`: Contains the core source code for the project.
  - `agents/`: Holds the definitions of different agent roles (e.g., Planner, Writer, Editor, Quizmaster).
  - `mcp_servers/`: Contains the MCP-conformant servers that expose tools to the agents.
    - `input_servers/`: Servers for processing input documents (e.g., `SlideDeckMCP`, `TranscriptMCP`).
    - `knowledge_servers/`: Servers for managing and retrieving knowledge (e.g., `OntologyMCP`, `LearningObjectivesMCP`).
    - `output_servers/`: Servers for handling the output book structure and content (e.g., `BookStructureMCP`, `ContentRepositoryMCP`).
    - `utility_servers/`: General-purpose utility servers (e.g., `StyleGuideMCP`, `GlossaryMCP`, `QuizBankMCP`).
  - `utils/`: Manages the overall workflow and coordination between agents using Langgraph.
- `requirements.txt`: A list of Python dependencies for this project.
- `.gitignore`: Specifies which files and directories to ignore in version control.

## Getting Started

1.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

