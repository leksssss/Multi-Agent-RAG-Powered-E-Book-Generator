import logging
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from langchain_core.prompts import ChatPromptTemplate
from src.utils.get_llm import get_llm

# Initialize MCP and LLM
mcp = FastMCP(
    "QuizBankMCP",
    "A tool for generating quizzes and questions based on provided text content.",
)

llm = get_llm()


class MultipleChoiceQuestion(BaseModel):
    """Data model for a single multiple-choice question."""

    question: str = Field(..., description="The multiple-choice question text.")
    options: list[str] = Field(
        ..., description="A list containing exactly 4 possible answer strings."
    )
    answer: str = Field(
        ...,
        description="The correct answer, which must be an exact match to one of the items in the 'options' list.",
    )


class Quiz(BaseModel):
    """Data model for a quiz, which is a list of multiple-choice questions."""

    questions: list[MultipleChoiceQuestion] = Field(
        ..., description="A list of multiple-choice question objects."
    )


@mcp.tool()
async def generate_multiple_choice_question(
    text_content: str, num_questions: int = 1
) -> list[MultipleChoiceQuestion]:
    """
    Generates multiple-choice questions from the given text content using an LLM.

    Args:
        text_content: The text to generate questions from.
        num_questions: The number of questions to generate.

    Returns:
        A list of multiple-choice questions.
    """
    logging.info(
        f"Generating {num_questions} multiple-choice questions using LLM for content snippet..."
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are an expert in creating educational content. "
                "Your task is to generate {num_questions} high-quality multiple-choice questions based on the provided text content. "
                "Ensure the questions accurately test understanding of the key concepts in the text. "
                "For each question, provide exactly 4 options and clearly indicate the correct answer. "
                "The 'answer' field must be one of the strings from the 'options' list. "
                "Your response must be a JSON object that strictly adheres to the provided schema.",
            ),
            ("human", "Here is the text content:\n\n---\n{text_content}\n---"),
        ]
    )

    structured_llm = llm.with_structured_output(Quiz)
    chain = prompt | structured_llm

    try:
        # Invoke the chain with the provided content
        result = await chain.ainvoke(
            {"text_content": text_content, "num_questions": num_questions}
        )
        logging.info(f"Successfully generated {len(result.questions)} questions.")
        return result.questions
    except Exception as e:
        logging.error(f"Error generating questions with LLM: {e}")
        return []


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="streamable-http", port=8001)