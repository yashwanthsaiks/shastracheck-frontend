import asyncio
import html
import re
from typing import Dict, List, Optional
import httpx
import numpy as np
from sentence_transformers import SentenceTransformer
from .normalizer import TextNormalizer


class HybridCorpusRetriever:
    EUROPE_PMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

    def __init__(
        self,
        normalizer: TextNormalizer,
        model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    ):
        self.normalizer = normalizer
        self.model_name = model_name
        self._encoder: Optional[SentenceTransformer] = None

    @property
    def encoder(self) -> SentenceTransformer:
        if self._encoder is None:
            self._encoder = SentenceTransformer(self.model_name)
        return self._encoder

    @staticmethod
    def _word_ngrams(text: str, n: int = 3) -> set:
        words = text.split()
        if len(words) < n:
            return set(words)
        return {" ".join(words[i : i + n]) for i in range(len(words) - n + 1)}

    @staticmethod
    def _jaccard(a: set, b: set) -> float:
        if not a or not b:
            return 0.0
        inter = len(a & b)
        union = len(a | b)
        return inter / union if union else 0.0

    @staticmethod
    def _cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom == 0.0:
            return 0.0
        return float(np.dot(a, b) / denom)

    def _build_search_query(self, sentences: List[str], concepts: List[str]) -> str:
        sample_text = " ".join(sentences[:4]).lower()
        tokens = re.findall(r"\b[a-z]{5,}\b", sample_text)
        stopwords = {
            "study", "studies", "results", "method", "methods", "patients",
            "group", "treatment", "effect", "effects", "using", "based",
            "among", "between", "significant", "analysis", "clinical", "activity",
        }
        keywords: List[str] = []
        for t in tokens:
            if t not in stopwords and t not in keywords:
                keywords.append(t)
            if len(keywords) >= 4:
                break

        concept_terms = [c.replace("concept_", "").replace("_", " ") for c in concepts[:3]]
        parts = concept_terms + keywords
        if not parts:
            parts = ["ayurveda", "pharmacology", "herbal"]

        query_terms = " OR ".join(f'"{p}"' for p in parts[:5])
        return f"({query_terms}) AND (ayurveda OR ayurvedic OR herbal)"

    async def fetch_europe_pmc_passages(self, query: str, max_results: int = 8) -> List[Dict]:
        params = {
            "query": query,
            "resultType": "core",
            "format": "json",
            "pageSize": max_results,
        }
        passages: List[Dict] = []

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(self.EUROPE_PMC_URL, params=params)
                resp.raise_for_status()
                data = resp.json()

            results = data.get("resultList", {}).get("result", [])
            for item in results:
                title = html.unescape(item.get("title") or "Untitled Ayurvedic Study")
                abstract_raw = item.get("abstractText") or ""
                abstract_clean = html.unescape(re.sub(r"<[^>]+>", " ", abstract_raw))
                abstract_clean = re.sub(r"\s+", " ", abstract_clean).strip()

                pmid = item.get("pmid") or item.get("id") or ""
                pmcid = item.get("pmcid") or ""
                source_url = (
                    f"https://europepmc.org/article/PMC/{pmcid}"
                    if pmcid
                    else (f"https://europepmc.org/article/MED/{pmid}" if pmid else "https://europepmc.org")
                )

                for chunk in self.normalizer.split_sentences(abstract_clean):
                    passages.append({
                        "title": title,
                        "url": source_url,
                        "text": chunk,
                    })
        except Exception:
            return []

        return passages

    async def score_sentences(
        self,
        sentences: List[str],
        detected_concepts: List[str],
        extra_corpus_texts: Optional[List[Dict]] = None,
    ) -> List[Dict]:
        query = self._build_search_query(sentences, detected_concepts)
        corpus = await self.fetch_europe_pmc_passages(query, max_results=8)

        if extra_corpus_texts:
            corpus.extend(extra_corpus_texts)

        if not corpus:
            return [
                {
                    "match_type": "none",
                    "combined_score": 0.0,
                    "lexical_score": 0.0,
                    "semantic_score": 0.0,
                    "synonym_overlap": 0.0,
                    "matched_concepts": [],
                    "matched_source": None,
                    "query_used": query,
                }
                for _ in sentences
            ]

        corpus_texts = [c["text"] for c in corpus]
        corpus_ascii = [self.normalizer.to_ascii_folded(t) for t in corpus_texts]
        corpus_canon = [self.normalizer.canonicalize_synonyms(t)[0] for t in corpus_texts]
        corpus_ngrams = [self._word_ngrams(t, n=3) for t in corpus_ascii]
        corpus_canon_ngrams = [self._word_ngrams(t, n=2) for t in corpus_canon]

        all_texts = sentences + corpus_texts
        embeddings = await asyncio.to_thread(
            self.encoder.encode, all_texts, normalize_embeddings=True
        )
        sent_embs = embeddings[: len(sentences)]
        corp_embs = embeddings[len(sentences) :]

        results: List[Dict] = []
        for idx, sent in enumerate(sentences):
            sent_ascii = self.normalizer.to_ascii_folded(sent)
            sent_canon, sent_concepts = self.normalizer.canonicalize_synonyms(sent)
            sent_ngrams = self._word_ngrams(sent_ascii, n=3)
            sent_canon_ngrams = self._word_ngrams(sent_canon, n=2)

            best_entry = None
            best_combined = 0.0
            best_sem_only = 0.0

            for c_idx, c_item in enumerate(corpus):
                lex_score = self._jaccard(sent_ngrams, corpus_ngrams[c_idx])
                canon_score = self._jaccard(sent_canon_ngrams, corpus_canon_ngrams[c_idx])
                sem_score = max(0.0, self._cosine_sim(sent_embs[idx], corp_embs[c_idx]))

                if sem_score > best_sem_only:
                    best_sem_only = sem_score

                synonym_boost = canon_score if (canon_score > lex_score and sent_concepts) else 0.0
                combined = (
                    0.40 * lex_score
                    + 0.42 * sem_score
                    + 0.18 * max(canon_score, synonym_boost)
                )

                if len(sent.split()) < 6:
                    combined *= 0.6

                if combined > best_combined:
                    best_combined = combined
                    if lex_score >= 0.35 or combined >= 0.72:
                        match_type = "verbatim_overlap"
                    elif synonym_boost >= 0.22 and sem_score >= 0.58:
                        match_type = "synonym_patchwriting"
                    elif sem_score >= 0.65:
                        match_type = "semantic_paraphrase"
                    else:
                        match_type = "none"

                    best_entry = {
                        "match_type": match_type,
                        "combined_score": round(min(combined, 1.0), 3),
                        "lexical_score": round(min(lex_score, 1.0), 3),
                        "semantic_score": round(min(sem_score, 1.0), 3),
                        "synonym_overlap": round(min(canon_score, 1.0), 3),
                        "matched_concepts": sent_concepts,
                        "matched_source": {
                            "title": c_item["title"],
                            "url": c_item["url"],
                            "excerpt": c_item["text"],
                        },
                        "query_used": query,
                    }

            if not best_entry or best_entry["match_type"] == "none":
                results.append({
                    "match_type": "none",
                    "combined_score": round(best_combined, 3),
                    "lexical_score": 0.0,
                    "semantic_score": round(best_sem_only, 3),
                    "synonym_overlap": 0.0,
                    "matched_concepts": sent_concepts,
                    "matched_source": best_entry["matched_source"] if best_entry else None,
                    "query_used": query,
                })
            else:
                results.append(best_entry)

        return results