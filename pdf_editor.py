
import os
from pathlib import Path
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas


BASE_DIR = Path(__file__).resolve().parent
MAX_FILE_SIZE = 100 * 1024 * 1024


# ============================================================
# PATH AND FILE SAFETY
# ============================================================

def safe_path(filename):
    path = Path(filename)

    if not path.is_absolute():
        path = BASE_DIR / path

    path = path.resolve()

    if not path.is_relative_to(BASE_DIR):
        raise ValueError("PDF files must be inside the AURA folder.")

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"File not found: {filename}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    if path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("PDF exceeds the 100 MB file size limit.")

    return path


def output_path(filename):
    path = Path(filename)

    if not path.is_absolute():
        path = BASE_DIR / path

    path = path.resolve()

    if not path.is_relative_to(BASE_DIR):
        raise ValueError("Output files must be saved inside the AURA folder.")

    if path.suffix.lower() != ".pdf":
        path = path.with_suffix(".pdf")

    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_reader(filename, password=None):
    path = safe_path(filename)
    reader = PdfReader(str(path))

    if reader.is_encrypted:
        if not password:
            raise ValueError(
                "This PDF is password-protected. Provide its correct password."
            )

        if reader.decrypt(password) == 0:
            raise ValueError("Incorrect PDF password.")

    return reader


def save_writer(writer, destination):
    destination = output_path(destination)

    temporary = destination.with_name(
        destination.stem + ".temporary.pdf"
    )

    try:
        with open(temporary, "wb") as file:
            writer.write(file)

        os.replace(temporary, destination)

    finally:
        if temporary.exists():
            temporary.unlink()

    return f"PDF saved successfully: {destination.name}"


def parse_pages(page_spec, total_pages):
    """
    Parse 1-based page numbers.
    Examples: 1,3,5-7 or 2-4
    """
    selected = []

    for part in str(page_spec).split(","):
        part = part.strip()

        if not part:
            continue

        if "-" in part:
            pieces = part.split("-", 1)
            start = int(pieces[0].strip())
            end = int(pieces[1].strip())

            if start > end:
                raise ValueError("Page ranges must go from lower to higher.")

            numbers = range(start, end + 1)

        else:
            numbers = [int(part)]

        for number in numbers:
            if number < 1 or number > total_pages:
                raise ValueError(
                    f"Page {number} does not exist. "
                    f"This PDF has {total_pages} pages."
                )

            if number - 1 not in selected:
                selected.append(number - 1)

    if not selected:
        raise ValueError("No valid pages were selected.")

    return selected


# ============================================================
# PDF INFORMATION AND READING
# ============================================================

def pdf_info(filename, password=None):
    reader = get_reader(filename, password)

    metadata = reader.metadata or {}

    return {
        "filename": Path(filename).name,
        "pages": len(reader.pages),
        "encrypted": reader.is_encrypted,
        "title": metadata.get("/Title", ""),
        "author": metadata.get("/Author", ""),
        "subject": metadata.get("/Subject", ""),
        "creator": metadata.get("/Creator", ""),
    }


def extract_text(filename, pages=None, password=None):
    reader = get_reader(filename, password)

    if pages:
        selected = parse_pages(pages, len(reader.pages))
    else:
        selected = range(len(reader.pages))

    output = []

    for index in selected:
        text = reader.pages[index].extract_text() or ""

        output.append(
            f"--- PAGE {index + 1} ---\n{text}"
        )

    return "\n\n".join(output)


# ============================================================
# MERGE PDF FILES
# ============================================================

def merge_pdfs(filenames, output="merged.pdf", passwords=None):
    if not isinstance(filenames, list) or len(filenames) < 2:
        raise ValueError("Provide at least two PDF filenames.")

    passwords = passwords or {}
    writer = PdfWriter()

    for filename in filenames:
        reader = get_reader(
            filename,
            passwords.get(str(filename))
        )
        writer.append(reader)

    return save_writer(writer, output)


# ============================================================
# SPLIT PDF FILES
# ============================================================

def split_pdf(filename, ranges, prefix="split", password=None):
    reader = get_reader(filename, password)

    if isinstance(ranges, str):
        ranges = [part.strip() for part in ranges.split(";") if part.strip()]

    if not ranges:
        raise ValueError(
            "Provide page ranges separated by semicolons, e.g. 1-3;4-6."
        )

    results = []

    for index, page_range in enumerate(ranges, start=1):
        selected = parse_pages(page_range, len(reader.pages))
        writer = PdfWriter()

        for page_index in selected:
            writer.add_page(reader.pages[page_index])

        destination = f"{prefix}_{index}.pdf"
        results.append(save_writer(writer, destination))

    return "\n".join(results)


# ============================================================
# EXTRACT SELECTED PAGES
# ============================================================

def extract_pages(filename, pages, output="extracted_pages.pdf",
                  password=None):
    reader = get_reader(filename, password)
    selected = parse_pages(pages, len(reader.pages))

    writer = PdfWriter()

    for index in selected:
        writer.add_page(reader.pages[index])

    return save_writer(writer, output)


# ============================================================
# DELETE SELECTED PAGES
# ============================================================

def delete_pages(filename, pages, output="edited.pdf", password=None):
    reader = get_reader(filename, password)
    selected = set(parse_pages(pages, len(reader.pages)))

    if len(selected) >= len(reader.pages):
        raise ValueError("You cannot delete every page from a PDF.")

    writer = PdfWriter()

    for index, page in enumerate(reader.pages):
        if index not in selected:
            writer.add_page(page)

    return save_writer(writer, output)


# ============================================================
# ROTATE SELECTED PAGES
# ============================================================

def rotate_pages(filename, pages, degrees=90,
                 output="rotated.pdf", password=None):
    reader = get_reader(filename, password)

    degrees = int(degrees)

    if degrees not in (90, 180, 270, -90, -180, -270):
        raise ValueError("Rotation must be 90, 180 or 270 degrees.")

    selected = set(parse_pages(pages, len(reader.pages)))
    writer = PdfWriter()

    for index, page in enumerate(reader.pages):
        if index in selected:
            page.rotate(degrees)

        writer.add_page(page)

    return save_writer(writer, output)


# ============================================================
# REORDER PAGES
# ============================================================

def reorder_pages(filename, order, output="reordered.pdf",
                  password=None):
    reader = get_reader(filename, password)

    if isinstance(order, str):
        order = [
            int(part.strip())
            for part in order.split(",")
            if part.strip()
        ]

    if len(order) != len(reader.pages):
        raise ValueError(
            "Provide every page number exactly once in the desired order."
        )

    if sorted(order) != list(range(1, len(reader.pages) + 1)):
        raise ValueError(
            "Page order must contain every page number exactly once."
        )

    writer = PdfWriter()

    for page_number in order:
        writer.add_page(reader.pages[page_number - 1])

    return save_writer(writer, output)


# ============================================================
# ADD TEXT TO A PDF PAGE
# ============================================================

def add_text_to_page(
    filename,
    text,
    page_number=1,
    x=60,
    y=60,
    font_size=12,
    output="text_added.pdf",
    password=None
):
    reader = get_reader(filename, password)

    if page_number < 1 or page_number > len(reader.pages):
        raise ValueError("Page number does not exist.")

    page = reader.pages[page_number - 1]

    packet = BytesIO()
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)

    pdf = canvas.Canvas(packet, pagesize=(width, height))
    pdf.setFont("Helvetica", float(font_size))

    # Draw text as individual lines.
    current_y = float(y)

    for line in str(text).splitlines():
        pdf.drawString(float(x), current_y, line)
        current_y -= float(font_size) * 1.4

    pdf.save()
    packet.seek(0)

    overlay = PdfReader(packet).pages[0]
    page.merge_page(overlay)

    writer = PdfWriter()

    for original_page in reader.pages:
        writer.add_page(original_page)

    return save_writer(writer, output)


# ============================================================
# ADD A TEXT WATERMARK
# ============================================================

def watermark_pdf(
    filename,
    watermark,
    output="watermarked.pdf",
    font_size=42,
    opacity=0.22,
    password=None
):
    reader = get_reader(filename, password)
    writer = PdfWriter()

    opacity = max(0.05, min(float(opacity), 1.0))

    for page in reader.pages:
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)

        packet = BytesIO()
        pdf = canvas.Canvas(packet, pagesize=(width, height))

        pdf.saveState()
        pdf.setFillColorRGB(0.55, 0.55, 0.55)

        try:
            pdf.setFillAlpha(opacity)
        except AttributeError:
            pass

        pdf.setFont("Helvetica-Bold", float(font_size))
        pdf.translate(width / 2, height / 2)
        pdf.rotate(35)
        pdf.drawCentredString(0, 0, str(watermark))
        pdf.restoreState()

        pdf.save()
        packet.seek(0)

        overlay = PdfReader(packet).pages[0]
        page.merge_page(overlay)
        writer.add_page(page)

    return save_writer(writer, output)


# ============================================================
# ADD HEADER AND FOOTER
# ============================================================

def add_header_footer(
    filename,
    header="",
    footer="",
    output="header_footer.pdf",
    password=None
):
    reader = get_reader(filename, password)
    writer = PdfWriter()

    for index, page in enumerate(reader.pages, start=1):
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)

        packet = BytesIO()
        pdf = canvas.Canvas(packet, pagesize=(width, height))
        pdf.setFont("Helvetica", 9)

        if header:
            pdf.drawString(40, height - 25, str(header))

        if footer:
            pdf.drawString(40, 20, str(footer))

        pdf.drawRightString(
            width - 40,
            20,
            f"Page {index} of {len(reader.pages)}"
        )

        pdf.save()
        packet.seek(0)

        overlay = PdfReader(packet).pages[0]
        page.merge_page(overlay)
        writer.add_page(page)

    return save_writer(writer, output)


# ============================================================
# COMPRESS PDF CONTENT STREAMS
# ============================================================

def compress_pdf(filename, output="compressed.pdf", password=None):
    reader = get_reader(filename, password)
    writer = PdfWriter()

    for page in reader.pages:
        page.compress_content_streams()
        writer.add_page(page)

    return save_writer(writer, output)


# ============================================================
# REMOVE PDF METADATA
# ============================================================

def clear_metadata(filename, output="metadata_cleared.pdf",
                   password=None):
    reader = get_reader(filename, password)
    writer = PdfWriter()

    for page in reader.pages:
        writer.add_page(page)

    writer.add_metadata({
        "/Title": "",
        "/Author": "",
        "/Subject": "",
        "/Creator": "",
        "/Producer": "AURA PDF Editor",
    })

    return save_writer(writer, output)


# ============================================================
# ADD OR UPDATE PDF METADATA
# ============================================================

def update_metadata(
    filename,
    title="",
    author="",
    subject="",
    output="metadata_updated.pdf",
    password=None
):
    reader = get_reader(filename, password)
    writer = PdfWriter()

    for page in reader.pages:
        writer.add_page(page)

    writer.add_metadata({
        "/Title": str(title),
        "/Author": str(author),
        "/Subject": str(subject),
        "/Creator": "AURA PDF Editor",
        "/Producer": "AURA PDF Editor",
    })

    return save_writer(writer, output)


# ============================================================
# COMMAND LINE TEST
# ============================================================

if __name__ == "__main__":
    print("=" * 50)
    print("AURA PDF EDITOR")
    print("=" * 50)
    print("1. PDF information")
    print("2. Extract PDF text")
    print("3. Merge PDFs")
    print("4. Split PDF")
    print("5. Rotate pages")
    print("6. Add watermark")

    choice = input("\nChoose an operation: ").strip()

    try:
        if choice == "1":
            filename = input("PDF filename: ")
            print(pdf_info(filename))

        elif choice == "2":
            filename = input("PDF filename: ")
            print(extract_text(filename))

        elif choice == "3":
            filenames = input(
                "Enter PDF filenames separated by commas: "
            ).split(",")

            output = input("Output filename: ").strip() or "merged.pdf"
            print(merge_pdfs([f.strip() for f in filenames], output))

        elif choice == "4":
            filename = input("PDF filename: ")
            ranges = input("Page ranges, e.g. 1-3;4-6: ")
            print(split_pdf(filename, ranges))

        elif choice == "5":
            filename = input("PDF filename: ")
            pages = input("Pages to rotate: ")
            degrees = int(input("Rotation degrees (90/180/270): "))
            print(rotate_pages(filename, pages, degrees))

        elif choice == "6":
            filename = input("PDF filename: ")
            watermark = input("Watermark text: ")
            print(watermark_pdf(filename, watermark))

        else:
            print("Invalid choice.")

    except Exception as error:
        print(f"ERROR: {type(error).__name__}: {error}")
