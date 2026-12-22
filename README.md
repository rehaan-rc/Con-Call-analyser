# Earnings Call Analyzer — Eternal Limited (ETERNAL)

An automated NLP pipeline and interactive Streamlit dashboard that analyzes consecutive quarterly earnings call transcripts (BSE/NSE filings) to extract **management tone shifts**, **dodged analyst questions**, **forward-looking guidance**, and **risk mentions**—with every finding linked to its exact **page and line number** in the source PDF.

---

## Key Features

- **Citation-Preserving PDF Parser (`src/parser.py`):** Extracts text via `pdfplumber`, tags every line with `(page, line)` coordinates, and splits transcripts into *Prepared Remarks* vs. *Q&A Session*.
- **FinBERT Sentiment Scoring (`src/sentiment.py`):** Runs `ProsusAI/finbert` locally over every line to compute positive, negative, and neutral probabilities and a net **Tone Score** (`share_positive - share_negative`).
- **Signal Extraction Engine (`src/analyzer.py`):** Groups Q&A lines into speaker turns to flag:
  - **Dodged Questions:** Pairs analyst questions with deflection/non-answer cues (e.g., *"not sharing"*, *"hard to predict"*, *"not disclosing"*, *"hard to comment"*).
  - **Guidance Mentions:** Tracks forward-looking statements on margins, store counts, targets, capex, and FY outlooks.
  - **Risk Mentions:** Categorizes mentions across *competition*, *costs*, *demand*, and *regulation*.
- **Interactive Dashboard (`app.py`):** Dual-axis Plotly chart tracking quarterly Tone Score vs. Dodged Questions, QoQ KPI deltas, and tabbed citation expanders for instant manual verification against the PDF.

---

## Sample Results: Eternal Limited (Q1 FY27 vs. Q2 FY27)

| Metric | Q1 FY27 | Q2 FY27 | QoQ Change |
| :--- | :---: | :---: | :---: |
| **Overall Tone Score (FinBERT)** | `+0.1192` | `+0.1389` | `+0.0197` |
| **Positive / Negative / Neutral Share** | `17.2% / 5.3% / 77.5%` | `16.2% / 2.3% / 81.5%` | Negative share `-3.0 pp` |
| **Dodged Questions** | `3` | `4` | `+1` |
| **Guidance Mentions** | `15` | `18` | `+3` |
| **Risk Mentions (Total)** | `30` | `15` | `-15` |

*Risk breakdown (Q1 → Q2 FY27):* Competition (`15 → 8`), Costs (`7 → 7`), Demand (`6 → 0`), Regulation (`2 → 0`).

---

## Repository Structure

```text
Con-Call-analyser/
├── app.py                  # Streamlit dashboard & dual-axis Plotly chart
├── data/
│   ├── ETERNAL_Q1FY27.pdf  # Q1 FY27 earnings call transcript
│   └── ETERNAL_Q2FY27.pdf  # Q2 FY27 earnings call transcript
├── src/
│   ├── parser.py           # pdfplumber line-level parser & section splitter
│   ├── sentiment.py        # ProsusAI/finbert sentiment scorer
│   └── analyzer.py         # Guidance, dodged Q&A, and risk extractor
├── requirements.txt
└── README.md
