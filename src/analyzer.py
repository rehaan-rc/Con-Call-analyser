import re
from typing import Dict, List
from src.parser import parse_transcript

GUIDANCE_PATTERNS = [
    r"\bguid(e|ance|ing)\b",
    r"\btarget(s|ing)?\b",
    r"\boutlook\b",
    r"\bexpect(s|ed|ing)?\b",
    r"\bstore(s)?\s+(count|addition|open|target)\b",
    r"\bmargin(s)?\b.*\b(reach|expand|improve|steady|breakeven|pct|%|bps)\b",
    r"\bcapex\b",
    r"\bfy\s?(27|28|29)\b",
]

DODGE_PATTERNS = [
    r"\bdifficult to (say|predict|comment|quantify|put a number)\b",
    r"\bhard to (say|predict|comment|quantify)\b",
    r"\btoo early to (say|comment|tell)\b",
    r"\bwe don'?t (disclose|share|break out|give|provide)\b",
    r"\bnot (disclosing|sharing|guiding|breaking out)\b",
    r"\bcan'?t (share|comment|give)\b",
    r"\bno specific (number|guidance|timeline)\b",
    r"\bwait and watch\b",
]

RISK_KEYWORDS = {
    "competition": [r"\bcompetit(ion|or|ive|ors)\b", r"\bdiscounting\b", r"\bmarket share\b"],
    "costs": [r"\bcost(s)?\b", r"\binflation\b", r"\bwage(s)?\b", r"\bretention\b", r"\bburn\b"],
    "demand": [r"\bslowdown\b", r"\bheadwind(s)?\b", r"\bdemand\b", r"\baov\b", r"\bdrop\b"],
    "regulation": [r"\bregulat(ion|ory|or)\b", r"\bgst\b", r"\btax\b", r"\bcompliance\b", r"\blaw\b"],
}

SPEAKER_RE = re.compile(r"^([A-Z][A-Za-z.\s]{1,35}):\s*(.*)$")


def build_turns(records: List[Dict]) -> List[Dict]:
    """Group consecutive PDF lines into speaker turns, keeping starting page/line."""
    turns = []
    current = None
    for rec in records:
        m = SPEAKER_RE.match(rec["text"])
        if m:
            if current:
                turns.append(current)
            current = {
                "speaker": m.group(1).strip(),
                "page": rec["page"],
                "line": rec["line"],
                "text": m.group(2).strip(),
            }
        elif current:
            current["text"] += " " + rec["text"]
    if current:
        turns.append(current)
    return turns


def extract_guidance(turns: List[Dict]) -> List[Dict]:
    regex = re.compile("|".join(GUIDANCE_PATTERNS), re.IGNORECASE)
    hits = []
    for t in turns:
        if regex.search(t["text"]) and not t["speaker"].lower().startswith("moderator"):
            hits.append({
                "speaker": t["speaker"],
                "page": t["page"],
                "line": t["line"],
                "quote": t["text"][:320],
            })
    return hits


def detect_dodged_questions(turns: List[Dict]) -> List[Dict]:
    dodge_re = re.compile("|".join(DODGE_PATTERNS), re.IGNORECASE)
    dodges = []
    for i in range(len(turns) - 1):
        q_turn = turns[i]
        a_turn = turns[i + 1]
        if "?" in q_turn["text"] and dodge_re.search(a_turn["text"]):
            match = dodge_re.search(a_turn["text"]).group(0)
            dodges.append({
                "analyst": q_turn["speaker"],
                "q_page": q_turn["page"],
                "q_line": q_turn["line"],
                "question": q_turn["text"][:220],
                "responder": a_turn["speaker"],
                "a_page": a_turn["page"],
                "a_line": a_turn["line"],
                "cue": match,
                "answer": a_turn["text"][:260],
            })
    return dodges


def extract_risks(turns: List[Dict]) -> Dict[str, List[Dict]]:
    categorized = {k: [] for k in RISK_KEYWORDS}
    for t in turns:
        if t["speaker"].lower().startswith("moderator"):
            continue
        for cat, pats in RISK_KEYWORDS.items():
            if any(re.search(p, t["text"], re.IGNORECASE) for p in pats):
                categorized[cat].append({
                    "speaker": t["speaker"],
                    "page": t["page"],
                    "line": t["line"],
                    "quote": t["text"][:260],
                })
    return categorized


def analyze_signals(pdf_path: str) -> Dict:
    parsed = parse_transcript(pdf_path)
    qa_turns = build_turns(parsed["sections"]["qa"])
    return {
        "file": pdf_path,
        "total_turns": len(qa_turns),
        "guidance": extract_guidance(qa_turns),
        "dodged_questions": detect_dodged_questions(qa_turns),
        "risks": extract_risks(qa_turns),
    }


if __name__ == "__main__":
    for path in ["data/ETERNAL_Q1FY27.pdf", "data/ETERNAL_Q2FY27.pdf"]:
        res = analyze_signals(path)
        print(f"\n=== {res['file']} ({res['total_turns']} Q&A turns) ===")
        print(f"Guidance mentions : {len(res['guidance'])}")
        print(f"Dodged questions  : {len(res['dodged_questions'])}")
        risk_counts = {k: len(v) for k, v in res["risks"].items()}
        print(f"Risk mentions     : {risk_counts}")
        if res["dodged_questions"]:
            d = res["dodged_questions"][0]
            print(f"  Sample dodge [p.{d['a_page']}, l.{d['a_line']}] cue='{d['cue']}'")
            print(f"    Q ({d['analyst']}): {d['question']}...")
            print(f"    A ({d['responder']}): {d['answer']}...")
