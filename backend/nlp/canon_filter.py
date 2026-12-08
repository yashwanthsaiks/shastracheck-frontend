import json
import re
from pathlib import Path
from typing import Dict, Optional
from rapidfuzz import fuzz
from .normalizer import TextNormalizer


class ClassicalCanonFilter:
    CITATION_PATTERN = re.compile(
        r"\b(ch\.?\s*su\.?|ch\.?\s*chi\.?|su\.?\s*su\.?|su\.?\s*chi\.?|ah\.?\s*su\.?|ah\.?\s*chi\.?|charaka|sushruta|ashtanga\s*hridaya|samhita)\b",
        re.IGNORECASE,
    )

    def __init__(self, canon_path: Path, normalizer: TextNormalizer):
        self.normalizer = normalizer
        with open(canon_path, "r", encoding="utf-8") as f:
            self.verses = json.load(f)

        for verse in self.verses:
            verse["_norm"] = self.normalizer.to_ascii_folded(
                verse.get("text_plain") or verse.get("text_iast", "")
            )

    def check_verse(self, sentence: str, threshold: float = 82.0) -> Optional[Dict]:
        norm_sent = self.normalizer.to_ascii_folded(sentence)
        if len(norm_sent) < 15:
            return None

        has_citation = bool(self.CITATION_PATTERN.search(sentence))
        best_match = None
        best_score = 0.0

        for verse in self.verses:
            target = verse["_norm"]
            if not target:
                continue
            score = fuzz.partial_ratio(norm_sent, target)
            if score > best_score:
                best_score = score
                best_match = verse

        if best_match and best_score >= threshold:
            return {
                "is_whitelisted": True,
                "score": round(best_score, 1),
                "source_id": best_match["id"],
                "source_title": best_match["source"],
                "source_excerpt": best_match["text_iast"],
                "has_explicit_citation": has_citation,
                "reason": (
                    f"Matches classical canon ({best_match['source']}, similarity {best_score:.1f}%)"
                    + (
                        " with explicit citation marker."
                        if has_citation
                        else " (recommend adding explicit Samhita citation)."
                    )
                ),
            }

        return None