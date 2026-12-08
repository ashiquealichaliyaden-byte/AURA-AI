"""AURA tool registry. Only explicitly registered operations can be called."""
from __future__ import annotations

import main as aura
import pdf_editor
import documents
import web_search


def _tool(name, description, properties, required=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required or [],
            },
        },
    }


def _string(description):
    return {"type": "string", "description": description}


def _integer(description):
    return {"type": "integer", "description": description}


TOOLS = [
    _tool("pdf_info", "Get page count and metadata for a PDF.", {"filename": _string("PDF path inside AURA folder")}, ["filename"]),
    _tool("pdf_extract_text", "Extract text from all PDF pages or selected pages. Page numbers are 1-based, e.g. 1,3,5-7.", {"filename": _string("PDF path inside AURA folder"), "pages": _string("Optional page list such as 1-3")}, ["filename"]),
    _tool("pdf_merge", "Merge two or more PDFs into a new PDF. Never overwrite originals.", {"filenames": {"type": "array", "items": _string("PDF path")}, "output": _string("Output PDF filename")}, ["filenames"]),
    _tool("pdf_split", "Split a PDF into separate files using semicolon-separated page ranges, e.g. 1-3;4-6.", {"filename": _string("Input PDF"), "ranges": _string("Page ranges separated by semicolons"), "prefix": _string("Output filename prefix")}, ["filename", "ranges"]),
    _tool("pdf_extract_pages", "Save selected pages into a new PDF.", {"filename": _string("Input PDF"), "pages": _string("Page list, e.g. 1,3-5"), "output": _string("Output filename")}, ["filename", "pages"]),
    _tool("pdf_delete_pages", "Delete selected pages and save a new PDF, preserving the original.", {"filename": _string("Input PDF"), "pages": _string("Page list"), "output": _string("Output filename")}, ["filename", "pages"]),
    _tool("pdf_rotate_pages", "Rotate selected PDF pages by 90, 180 or 270 degrees and save a copy.", {"filename": _string("Input PDF"), "pages": _string("Page list"), "degrees": _integer("90, 180 or 270"), "output": _string("Output filename")}, ["filename", "pages"]),
    _tool("pdf_reorder_pages", "Reorder every page in a PDF. Example order: 3,1,2.", {"filename": _string("Input PDF"), "order": _string("Complete page order, comma-separated"), "output": _string("Output filename")}, ["filename", "order"]),
    _tool("pdf_add_text", "Overlay new text onto a PDF page. This does not alter existing text objects.", {"filename": _string("Input PDF"), "text": _string("Text to overlay"), "page_number": _integer("1-based page number"), "x": _integer("Horizontal position"), "y": _integer("Vertical position"), "font_size": _integer("Font size"), "output": _string("Output filename")}, ["filename", "text"]),
    _tool("pdf_watermark", "Add a text watermark to every page and save a copy.", {"filename": _string("Input PDF"), "watermark": _string("Watermark text"), "output": _string("Output filename")}, ["filename", "watermark"]),
    _tool("pdf_header_footer", "Add header, footer and page numbers to a new PDF copy.", {"filename": _string("Input PDF"), "header": _string("Header text"), "footer": _string("Footer text"), "output": _string("Output filename")}, ["filename"]),
    _tool("pdf_compress", "Compress PDF page content streams and save a copy; size reduction is not guaranteed.", {"filename": _string("Input PDF"), "output": _string("Output filename")}, ["filename"]),
    _tool("pdf_clear_metadata", "Clear common PDF metadata fields in a new copy.", {"filename": _string("Input PDF"), "output": _string("Output filename")}, ["filename"]),
    _tool("pdf_update_metadata", "Update title, author and subject metadata in a new PDF copy.", {"filename": _string("Input PDF"), "title": _string("Document title"), "author": _string("Author"), "subject": _string("Subject"), "output": _string("Output filename")}, ["filename"]),
    _tool("read_document", "Read a supported document inside the AURA folder.", {"filename": _string("Document filename")}, ["filename"]),
    _tool("list_documents", "List supported documents in the AURA project folder.", {}),
    _tool("summarise_document", "Summarise a document stored inside the AURA folder.", {"filename": _string("Document filename")}, ["filename"]),
    _tool("remember", "Save a fact to AURA's persistent memory.", {"fact": _string("Fact to remember")}, ["fact"]),
    _tool("recall_memories", "List saved AURA memories.", {}),
    _tool("add_note", "Save a note.", {"content": _string("Note content")}, ["content"]),
    _tool("show_notes", "List saved notes.", {}),
    _tool("add_task", "Add a task.", {"content": _string("Task description")}, ["content"]),
    _tool("show_tasks", "List tasks.", {}),
    _tool("complete_task", "Mark a task completed using its numeric ID.", {"task_id": _integer("Task ID")}, ["task_id"]),
    _tool("calculate", "Safely calculate a mathematical expression.", {"expression": _string("Arithmetic expression")}, ["expression"]),
    _tool("computer_info", "Show basic computer information.", {}),
    _tool("open_website", "Open an approved website or application using AURA's allowlist.", {"name": _string("Approved app or website name")}, ["name"]),
    _tool("web_search", "Search the live web and return result titles, snippets and source URLs.", {"query": _string("Search query"), "max_results": _integer("Number of results, 1 to 10")}, ["query"]),
    _tool("news_search", "Search recent news stories and return source URLs.", {"query": _string("News search query"), "max_results": _integer("Number of results, 1 to 10")}, ["query"]),
    _tool("image_search", "Find image search results and their source pages.", {"query": _string("Image search query"), "max_results": _integer("Number of results, 1 to 8")}, ["query"]),
    _tool("video_search", "Find video search results and their source URLs.", {"query": _string("Video search query"), "max_results": _integer("Number of results, 1 to 8")}, ["query"]),
    _tool("read_webpage", "Read and extract text from a public HTTP or HTTPS webpage. Private/local addresses are blocked.", {"url": _string("Full public webpage URL")}, ["url"]),
    _tool("deep_research", "Run several related web searches for a broader research overview.", {"topic": _string("Research topic")}, ["topic"]),
]


def execute_tool(name, arguments=None):
    args = arguments or {}
    try:
        if name == "pdf_info": return pdf_editor.pdf_info(args["filename"])
        if name == "pdf_extract_text": return pdf_editor.extract_text(args["filename"], args.get("pages"))
        if name == "pdf_merge": return pdf_editor.merge_pdfs(args["filenames"], args.get("output", "merged.pdf"))
        if name == "pdf_split": return pdf_editor.split_pdf(args["filename"], args["ranges"], args.get("prefix", "split"))
        if name == "pdf_extract_pages": return pdf_editor.extract_pages(args["filename"], args["pages"], args.get("output", "extracted_pages.pdf"))
        if name == "pdf_delete_pages": return pdf_editor.delete_pages(args["filename"], args["pages"], args.get("output", "edited.pdf"))
        if name == "pdf_rotate_pages": return pdf_editor.rotate_pages(args["filename"], args["pages"], args.get("degrees", 90), args.get("output", "rotated.pdf"))
        if name == "pdf_reorder_pages": return pdf_editor.reorder_pages(args["filename"], args["order"], args.get("output", "reordered.pdf"))
        if name == "pdf_add_text": return pdf_editor.add_text_to_page(args["filename"], args["text"], args.get("page_number", 1), args.get("x", 60), args.get("y", 60), args.get("font_size", 12), args.get("output", "text_added.pdf"))
        if name == "pdf_watermark": return pdf_editor.watermark_pdf(args["filename"], args["watermark"], args.get("output", "watermarked.pdf"))
        if name == "pdf_header_footer": return pdf_editor.add_header_footer(args["filename"], args.get("header", ""), args.get("footer", ""), args.get("output", "header_footer.pdf"))
        if name == "pdf_compress": return pdf_editor.compress_pdf(args["filename"], args.get("output", "compressed.pdf"))
        if name == "pdf_clear_metadata": return pdf_editor.clear_metadata(args["filename"], args.get("output", "metadata_cleared.pdf"))
        if name == "pdf_update_metadata": return pdf_editor.update_metadata(args["filename"], args.get("title", ""), args.get("author", ""), args.get("subject", ""), args.get("output", "metadata_updated.pdf"))
        if name == "read_document": return documents.read_document(args["filename"])
        if name == "list_documents": return documents.list_documents()
        if name == "summarise_document": return documents.summarise_document(args["filename"])
        if name == "remember": return aura.remember(args["fact"])
        if name == "recall_memories": return aura.recall_memories()
        if name == "add_note": return aura.add_note(args["content"])
        if name == "show_notes": return aura.show_notes()
        if name == "add_task": return aura.add_task(args["content"])
        if name == "show_tasks": return aura.show_tasks()
        if name == "complete_task": return aura.complete_task(args["task_id"])
        if name == "calculate": return aura.safe_calculate(args["expression"])
        if name == "computer_info": return aura.computer_info()
        if name == "open_website": return aura.open_website(args["name"])
        if name == "web_search": return web_search.search_web(args["query"], args.get("max_results", 6))
        if name == "news_search": return web_search.search_news(args["query"], args.get("max_results", 6))
        if name == "image_search": return web_search.search_images(args["query"], args.get("max_results", 5))
        if name == "video_search": return web_search.search_videos(args["query"], args.get("max_results", 5))
        if name == "read_webpage": return web_search.read_webpage(args["url"])
        if name == "deep_research": return web_search.deep_research(args["topic"])
        return f"Unknown tool: {name}"
    except Exception as exc:
        return f"{name} failed: {type(exc).__name__}: {exc}"


def list_tools():
    return [item["function"]["name"] for item in TOOLS]
