import re
from typing import Dict, List
import pdfplumber


def extract_lines_with_citations(pdf_path: str) -> List[Dict]:
    """Extract every non-empty line from a PDF with page and line numbers."""
    records = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_idx, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            for line_idx, raw_line in enumerate(text.splitlines(), start=1):
                line = raw_line.strip()
                if line:
                    records.append({
                        "page": page_idx,
                        "line": line_idx,
                        "text": line,
                    })
    return records


def split_sections(records: List[Dict]) -> Dict[str, List[Dict]]:
    """
    Split transcript lines into 'prepared_remarks' and 'qa'
    by detecting standard conference call moderator cues.
    """
    qa_patterns = [
        r"\bquestion[- ]and[- ]answer\b",
        r"\bopen the floor for questions\b",
        r"\bfirst question\b",
        r"\bwe will now begin the question\b",
    ]
    qa_regex = re.compile("|".join(qa_patterns), re.IGNORECASE)

    split_idx = None
    for idx, rec in enumerate(records):
        if qa_regex.search(rec["text"]):
            split_idx = idx
            break

    if split_idx is None:
        return {"prepared_remarks": records, "qa": []}

    return {
        "prepared_remarks": records[:split_idx],
        "qa": records[split_idx:],
    }


def parse_transcript(pdf_path: str) -> Dict:
    lines = extract_lines_with_citations(pdf_path)
    sections = split_sections(lines)
    return {
        "file": pdf_path,
        "total_lines": len(lines),
        "prepared_remarks_lines": len(sections["prepared_remarks"]),
        "qa_lines": len(sections["qa"]),
        "sections": sections,
    }

if __name__ == "__main__":
    sample = "data/ETERNAL_Q2FY27.pdf"
    parsed = parse_transcript(sample)
    print(f"File: {parsed['file']}")
    print(f"Total lines: {parsed['total_lines']}")
    print(f"Prepared Remarks lines: {parsed['prepared_remarks_lines']}")
    print(f"Q&A lines: {parsed['qa_lines']}")
    if parsed["sections"]["qa"]:
        first_qa = parsed["sections"]["qa"][0]
        print(f"Q&A starts at Page {first_qa['page']}, Line {first_qa['line']}: {first_qa['text']}")
