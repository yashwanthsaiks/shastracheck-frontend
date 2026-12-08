import json
import re
from pathlib import Path
from typing import Dict, List, Tuple
from indic_transliteration import sanscript
from indic_transliteration.sanscript import transliterate


class TextNormalizer:
    def __init__(self, ontology_path: Path):
        with open(ontology_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        # Map every normalized surface variant -> canonical concept ID
        self.variant_to_concept: Dict[str, str] = {}
        for concept_id, variants in raw.get("concepts", {}).items():
            for v in variants:
                v_clean = self.to_ascii_folded(v.lower().strip())
                if v_clean:
                    self.variant_to_concept[v_clean] = concept_id.lower()

        # Longer phrases match first so multi-word names do not get partially clipped
        self._sorted_variants = sorted(
            self.variant_to_concept.keys(), key=len, reverse=True
        )

    @staticmethod
    def has_devanagari(text: str) -> bool:
        return bool(re.search(r"[\u0900-\u097F]", text))

    @staticmethod
    def to_iast(text: str) -> str:
        if re.search(r"[\u0900-\u097F]", text):
            try:
                return transliterate(text, sanscript.DEVANAGARI, sanscript.IAST)
            except Exception:
                return text
        return text

    @staticmethod
    def to_ascii_folded(text: str) -> str:
        """Converts Devanagari -> IAST -> plain ASCII without diacritics."""
        iast = TextNormalizer.to_iast(text).lower()
        diacritic_map = str.maketrans({
            "ā": "a", "ī": "i", "ū": "u", "ṛ": "r", "ṝ": "r",
            "ḷ": "l", "ḹ": "l", "ē": "e", "ō": "o", "ṃ": "m",
            "ṁ": "m", "ḥ": "h", "ṅ": "n", "ñ": "n", "ṭ": "t",
            "ḍ": "d", "ṇ": "n", "ś": "s", "ṣ": "s",
        })
        folded = iast.translate(diacritic_map)
        folded = re.sub(r"[^a-z0-9\s]", " ", folded)
        return re.sub(r"\s+", " ", folded).strip()

    def canonicalize_synonyms(self, text: str) -> Tuple[str, List[str]]:
        """
        Replaces Sanskrit, Latin binomial, and biomedical terms with shared concept IDs.
        Returns (canonicalized_text, matched_concepts).
        """
        base = self.to_ascii_folded(text)
        matched_concepts: List[str] = []

        for variant in self._sorted_variants:
            pattern = r"\b" + re.escape(variant) + r"\b"
            if re.search(pattern, base):
                concept = self.variant_to_concept[variant]
                if concept not in matched_concepts:
                    matched_concepts.append(concept)
                base = re.sub(pattern, f" {concept} ", base)

        cleaned = re.sub(r"\s+", " ", base).strip()
        return cleaned, matched_concepts

    @staticmethod
    def split_sentences(text: str) -> List[str]:
        """Splits manuscript into analyzable sentences and verse lines."""
        normalized_breaks = text.replace("\r\n", "\n").strip()
        if not normalized_breaks:
            return []

        raw_parts = re.split(r"(?<=[.!?।॥])\s+|\n{2,}", normalized_breaks)
        sentences: List[str] = []
        for part in raw_parts:
            part = part.strip()
            if len(part) >= 12:
                sentences.append(part)
        return sentences