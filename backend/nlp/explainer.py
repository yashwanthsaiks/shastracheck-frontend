import os
from typing import Dict
import httpx


class MatchExplainer:
    def __init__(self):
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()

    async def explain(self, candidate_sentence: str, match_info: Dict) -> str:
        match_type = match_info.get("match_type")
        if match_type in (None, "none"):
            return "No significant lexical, synonym-normalized, or semantic match detected in indexed sources."

        source = match_info.get("matched_source") or {}
        source_title = source.get("title", "indexed reference")
        source_excerpt = source.get("excerpt", "")
        concepts = match_info.get("matched_concepts") or []

        if match_type == "verbatim_overlap":
            fallback = (
                f"High n-gram overlap ({int(match_info['lexical_score'] * 100)}% lexical Jaccard) with "
                f"\"{source_title}\". Quote directly with citation or rephrase in your own words."
            )
        elif match_type == "synonym_patchwriting":
            concept_str = ", ".join(c.replace("concept_", "") for c in concepts) or "Ayurvedic terms"
            fallback = (
                f"Structural similarity ({int(match_info['semantic_score'] * 100)}% semantic) with "
                f"\"{source_title}\" after normalizing {concept_str} synonyms/transliterations. "
                "Verify attribution to avoid patchwriting."
            )
        else:
            fallback = (
                f"High semantic similarity ({int(match_info['semantic_score'] * 100)}%) to a passage in "
                f"\"{source_title}\" despite different wording. Ensure proper citation."
            )

        if not self.gemini_api_key:
            return fallback

        prompt = (
            "You are an academic integrity reviewer for Ayurvedic research articles. "
            "In 1-2 crisp sentences, explain why the candidate sentence resembles the reference passage "
            f"under classification '{match_type}'. Be objective and concrete.\n\n"
            f"Candidate: {candidate_sentence}\n"
            f"Reference ({source_title}): {source_excerpt}"
        )

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        )
        payload = {"contents": [{"parts": [{"text": prompt}]}]}

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                return text or fallback
        except Exception:
            return fallback