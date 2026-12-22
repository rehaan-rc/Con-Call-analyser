from typing import Dict, List
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from src.parser import parse_transcript

MODEL_NAME = "ProsusAI/finbert"


class FinBERTScorer:
    def __init__(self, model_name: str = MODEL_NAME):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name)
        self.model.eval()
        self.labels = [self.model.config.id2label[i].lower() for i in range(len(self.model.config.id2label))]

    def score_lines(self, records: List[Dict], batch_size: int = 16) -> List[Dict]:
        """Score each transcript line while preserving page and line citations."""
        # Skip ultra-short lines (headers, page numbers, single names)
        valid_records = [r for r in records if len(r["text"].split()) >= 5]
        results = []

        for i in range(0, len(valid_records), batch_size):
            batch = valid_records[i : i + batch_size]
            texts = [r["text"] for r in batch]
            inputs = self.tokenizer(
                texts,
                padding=True,
                truncation=True,
                max_length=128,
                return_tensors="pt",
            )
            with torch.no_grad():
                logits = self.model(**inputs).logits
                probs = torch.softmax(logits, dim=-1).tolist()

            for rec, prob_vec in zip(batch, probs):
                prob_map = {label: p for label, p in zip(self.labels, prob_vec)}
                pred_label = max(prob_map, key=prob_map.get)
                # Polarity: positive probability minus negative probability
                polarity = prob_map.get("positive", 0.0) - prob_map.get("negative", 0.0)
                results.append({
                    **rec,
                    "label": pred_label,
                    "polarity": round(polarity, 4),
                    "positive": round(prob_map.get("positive", 0.0), 4),
                    "negative": round(prob_map.get("negative", 0.0), 4),
                    "neutral": round(prob_map.get("neutral", 0.0), 4),
                })
        return results


def summarize_section(scored_lines: List[Dict]) -> Dict:
    """Compute share of positive/negative/neutral lines and net Tone Score."""
    total = len(scored_lines)
    if total == 0:
        return {
            "count": 0,
            "tone_score": 0.0,
            "avg_polarity": 0.0,
            "positive_pct": 0.0,
            "negative_pct": 0.0,
            "neutral_pct": 0.0,
        }

    pos = sum(1 for r in scored_lines if r["label"] == "positive")
    neg = sum(1 for r in scored_lines if r["label"] == "negative")
    neu = sum(1 for r in scored_lines if r["label"] == "neutral")
    avg_pol = sum(r["polarity"] for r in scored_lines) / total

    # Matches the guide: share of positive minus share of negative
    tone_score = (pos - neg) / total
    return {
        "count": total,
        "tone_score": round(tone_score, 4),
        "avg_polarity": round(avg_pol, 4),
        "positive_pct": round(100 * pos / total, 1),
        "negative_pct": round(100 * neg / total, 1),
        "neutral_pct": round(100 * neu / total, 1),
    }


def analyze_quarter(pdf_path: str, scorer: FinBERTScorer) -> Dict:
    parsed = parse_transcript(pdf_path)
    prep_scored = scorer.score_lines(parsed["sections"]["prepared_remarks"])
    qa_scored = scorer.score_lines(parsed["sections"]["qa"])
    all_scored = prep_scored + qa_scored

    return {
        "file": pdf_path,
        "overall": summarize_section(all_scored),
        "prepared_remarks": summarize_section(prep_scored),
        "qa": summarize_section(qa_scored),
        "top_positive": sorted(qa_scored, key=lambda x: x["polarity"], reverse=True)[:3],
        "top_negative": sorted(qa_scored, key=lambda x: x["polarity"])[:3],
    }


if __name__ == "__main__":
    print("Loading FinBERT (first run downloads ~440MB model weights)...")
    scorer = FinBERTScorer()

    for path in ["data/ETERNAL_Q1FY27.pdf", "data/ETERNAL_Q2FY27.pdf"]:
        res = analyze_quarter(path, scorer)
        print(f"\n=== {res['file']} ===")
        print(f"Overall Tone Score : {res['overall']['tone_score']:+.4f} "
              f"(+{res['overall']['positive_pct']}% / -{res['overall']['negative_pct']}% / {res['overall']['neutral_pct']}% neu)")
        print(f"Prepared Remarks   : {res['prepared_remarks']['tone_score']:+.4f} ({res['prepared_remarks']['count']} lines)")
        print(f"Q&A Session        : {res['qa']['tone_score']:+.4f} ({res['qa']['count']} lines)")
        print("Most negative Q&A line:")
        if res["top_negative"]:
            worst = res["top_negative"][0]
            print(f"  [p.{worst['page']}, l.{worst['line']}] ({worst['polarity']:+.2f}) {worst['text']}")
