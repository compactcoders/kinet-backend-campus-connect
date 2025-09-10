import fitz  # PyMuPDF
import re

def extract_schedule_from_pdf(file_path):
    doc = fitz.open(file_path)
    text = ""

    for page in doc:
        text += page.get_text()

    doc.close()

    # Example: extract lines that look like schedule entries
    # E.g., "09:00 AM - Math", "10:30 AM - Physics Lab"
    schedule_lines = []
    pattern = r"\b(?:[01]?[0-9]|2[0-3]):[0-5][0-9]\s*(?:AM|PM|am|pm)?\s*[-–]\s*.*"

    for line in text.split('\n'):
        line = line.strip()
        if re.match(pattern, line):
            schedule_lines.append(line)

    return schedule_lines
