import logging
import json
import fitz  # PyMuPDF
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from pathlib import Path

# Initialize MCP
mcp = FastMCP(
    "slide_deck_title",
    "A tool for parsing slide decks (PDFs) and extracting information.",
)

class SlideTitles(BaseModel):
    """Data model for slide titles extracted from a presentation."""
    titles: list[str] = Field(..., description="A list of titles from the slides.")

def get_slide_title(page):
    blocks = page.get_text("dict", flags=11)["blocks"]
    if not blocks:
        return None

    max_font_size = 0
    title_text = ""

    # Find the maximum font size on the page
    for b in blocks:
        if "lines" in b:
            for l in b["lines"]:
                if "spans" in l:
                    for s in l["spans"]:
                        if s["size"] > max_font_size:
                            max_font_size = s["size"]

    # Concatenate all text with the maximum font size
    for b in blocks:
        if "lines" in b:
            for l in b["lines"]:
                if "spans" in l:
                    for s in l["spans"]:
                        if s["size"] == max_font_size:
                            title_text += s["text"] + " "
    
    return title_text.strip() if title_text else None

@mcp.tool()
async def extract_titles_from_slides(chapter_name: str) -> SlideTitles:
    
    # Construct absolute paths using Path
    workspace_root = Path(__file__).resolve().parents[3]
    chapter_map_path = workspace_root / "dataset" / "chapter_names.json"
    slides_dir = workspace_root / "dataset" / "slides"

    try:
        with open(chapter_map_path, 'r') as f:
            chapter_map = json.load(f)
    except FileNotFoundError:
        logging.error(f"Chapter map file not found at: {chapter_map_path}")
        return SlideTitles(titles=[])
    except json.JSONDecodeError:
        logging.error(f"Error decoding JSON from: {chapter_map_path}")
        return SlideTitles(titles=[])

    slide_names = chapter_map.get(chapter_name)
    if not slide_names:
        logging.warning(f"No slides found for chapter: {chapter_name}")
        return SlideTitles(titles=[])

    logging.info(f"Found slide names for {chapter_name}: {slide_names}")
    
    all_titles = []
    for slide_name in slide_names:
        pdf_path = slides_dir / f"{slide_name}.pdf"
        
        if not pdf_path.exists():
            logging.warning(f"PDF file not found: {pdf_path}")
            continue

        try:
            doc = fitz.open(str(pdf_path))
            page_titles = []
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                title = get_slide_title(page)
                if title:
                    page_titles.append(title)
            doc.close()

            all_titles.extend(page_titles)
            
        except Exception as e:
            logging.error(f"Error processing PDF {pdf_path}: {e}")
    
    logging.info(f"Total titles found for chapter {chapter_name}: {len(all_titles)}")
    return SlideTitles(titles=all_titles)

if __name__ == "__main__":
    logging.basicConfig(level=logging.ERROR)
    mcp.run(transport="stdio")