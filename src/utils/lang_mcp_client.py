import asyncio
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langchain_openai import ChatOpenAI  # Use LangChain's OpenAI-compatible chat model


async def main():
    # Instantiate the chat model pointing to your LMStudio local server
    llm = ChatOpenAI(
        model="gemma3:12b",  # or the model name your LMStudio serves
        openai_api_base="http://localhost:1234/v1",
        openai_api_key="EMPTY",  # LMStudio usually does not require a key; use "EMPTY" or ""
        temperature=0,
    )

    client = MultiServerMCPClient(
        {
            "math": {
                "command": "python",
                "args": [r"C:\home\ananth\research\my_projects\2025_batch2_may_june\core\session_7_agents\math_server.py"],
                "transport": "stdio",
            },
            "weather": {
                "url": "http://localhost:8000/mcp",
                "transport": "streamable_http",
            }
        }
    )
    tools = await client.get_tools()
    print("tools = ", tools)
    agent = create_react_agent(
        llm,
        tools,
        messages_modifier="If the question can't be answered by the given tools, use your internal knowledge to answer this"
    )
    math_response = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "what's (3 + 5) x 12?"}]}
    )
    print("Math response:", math_response)

    weather_response = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "what is the weather in Bangalore?"}]}
    )
    print("Weather response:", weather_response)

if __name__ == "__main__":
    asyncio.run(main())
