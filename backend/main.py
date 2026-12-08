import asyncio
import io
import os
from pathlib import Path
from typing import List, Optional
from docx import Document
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, HttpUrl
import trafilatura

from nlp.normalizer import TextNormalizer
from nlp.canon_filter import ClassicalCanonFilter
from nlp.retriever import HybridCorpusRetriever
from nlp.explainer import MatchExplainer

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

app = FastAPI(
    title="ShastraCheck API",
    description="Ingestion (.txt/.docx/URL) and plagiarism analysis API for Ayurvedic research",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

normalizer = TextNormalizer(DATA_DIR / "ayurveda_ontology.json")
canon_filter = ClassicalCanonFilter(DATA_DIR / "classical_canon.json", normalizer)
retriever = HybridCorpusRetriever(normalizer)
explainer = MatchExplainer()


class IngestResponse(BaseModel):
    source_type: str
    source_name: str
    char_count: int
    extracted_text: str


class DetectPlagiarismRequest(BaseModel):
    text: str = Field(..., min_length=20, description="Manuscript text to check")
    include_explanations: bool = True


class SentenceFinding(BaseModel):
    index: int
    text: str
    status: str
    risk_contribution: float
    explanation: str
    canon_info: Optional[dict] = None
    match_info: Optional[dict] = None


class DetectPlagiarismResponse(BaseModel):
    adjusted_plagiarism_score: float
    raw_similarity_score: float
    whitelisted_canon_count: int
    flagged_count: int
    total_sentences: int
    detected_concepts: List[str]
    script_stats: dict
    findings: List[SentenceFinding]


def _extract_docx_text(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    return "\n\n".join(paragraphs)


def _extract_txt_text(file_bytes: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return file_bytes.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="Unable to decode uploaded text file.")


async def _extract_url_text(url: str) -> str:
    downloaded = await asyncio.to_thread(trafilatura.fetch_url, url)
    if not downloaded:
        raise HTTPException(
            status_code=422,
            detail="Could not download content from the provided URL.",
        )
    extracted = await asyncio.to_thread(
        trafilatura.extract,
        downloaded,
        include_comments=False,
        include_tables=False,
        favor_precision=True,
    )
    if not extracted or len(extracted.strip()) < 30:
        raise HTTPException(
            status_code=422,
            detail="Could not extract sufficient readable text from URL.",
        )
    return extracted.strip()


@app.get("/health")
async def health():
    return {"status": "ok", "service": "shastracheck-api"}


@app.post("/ingest", response_model=IngestResponse)
async def ingest_source(
    file: Optional[UploadFile] = File(default=None),
    url: Optional[HttpUrl] = Form(default=None),
):
    """
    Upload a .txt or .docx/.doc file OR provide a URL to extract clean manuscript text.
    """
    if file is not None:
        filename = (file.filename or "uploaded_file").strip()
        ext = Path(filename).suffix.lower()
        raw_bytes = await file.read()

        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        if ext == ".txt":
            text = _extract_txt_text(raw_bytes)
            source_type = "txt"
        elif ext == ".docx":
            try:
                text = await asyncio.to_thread(_extract_docx_text, raw_bytes)
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Invalid .docx file: {exc}")
            source_type = "docx"
        elif ext == ".doc":
            raise HTTPException(
                status_code=400,
                detail="Legacy binary .doc files are not directly supported; please save as .docx or .txt.",
            )
        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Please upload a .txt or .docx file.",
            )

        if len(text) < 20:
            raise HTTPException(status_code=422, detail="Extracted file text is too short.")

        return IngestResponse(
            source_type=source_type,
            source_name=filename,
            char_count=len(text),
            extracted_text=text,
        )

    if url is not None:
        url_str = str(url)
        text = await _extract_url_text(url_str)
        return IngestResponse(
            source_type="url",
            source_name=url_str,
            char_count=len(text),
            extracted_text=text,
        )

    raise HTTPException(
        status_code=400,
        detail="Provide either a file (.txt / .docx) or a valid URL.",
    )


@app.post("/detect-plagiarism", response_model=DetectPlagiarismResponse)
async def detect_plagiarism(req: DetectPlagiarismRequest):
    """
    Analyze manuscript text for classical canon quotes, synonym patchwriting,
    verbatim overlap, and semantic similarity against open-access sources.
    """
    sentences = normalizer.split_sentences(req.text)
    if not sentences:
        raise HTTPException(status_code=400, detail="No valid sentences found in input text.")

    _, all_concepts = normalizer.canonicalize_synonyms(req.text)
    devanagari_sentences = sum(1 for s in sentences if normalizer.has_devanagari(s))

    canon_matches = [canon_filter.check_verse(s) for s in sentences]

    non_canon_indices = [i for i, c in enumerate(canon_matches) if c is None]
    non_canon_sentences = [sentences[i] for i in non_canon_indices]

    hybrid_scores = await retriever.score_sentences(non_canon_sentences, all_concepts)
    hybrid_by_idx = {
        orig_idx: hybrid_scores[pos]
        for pos, orig_idx in enumerate(non_canon_indices)
    }

    findings: List[SentenceFinding] = []
    whitelisted_count = 0
    flagged_count = 0
    adjusted_points = 0.0
    raw_points = 0.0

    for idx, sent in enumerate(sentences):
        c_match = canon_matches[idx]
        if c_match is not None:
            whitelisted_count += 1
            raw_points += 0.85
            findings.append(
                SentenceFinding(
                    index=idx,
                    text=sent,
                    status="whitelisted_canon",
                    risk_contribution=0.0,
                    explanation=c_match["reason"],
                    canon_info=c_match,
                    match_info=None,
                )
            )
            continue

        h_info = hybrid_by_idx[idx]
        m_type = h_info["match_type"]
        score = h_info["combined_score"]
        raw_points += score

        if m_type == "none":
            findings.append(
                SentenceFinding(
                    index=idx,
                    text=sent,
                    status="clean",
                    risk_contribution=0.0,
                    explanation="No significant overlap detected in indexed open-access sources.",
                    canon_info=None,
                    match_info=h_info,
                )
            )
            continue

        flagged_count += 1
        weight = {
            "verbatim_overlap": 1.0,
            "synonym_patchwriting": 0.85,
            "semantic_paraphrase": 0.65,
        }.get(m_type, 0.5)

        risk_val = round(min(score * weight, 1.0), 3)
        adjusted_points += risk_val

        exp_text = (
            await explainer.explain(sent, h_info)
            if req.include_explanations
            else f"Flagged as {m_type} (combined score {score:.2f})."
        )

        findings.append(
            SentenceFinding(
                index=idx,
                text=sent,
                status=m_type,
                risk_contribution=risk_val,
                explanation=exp_text,
                canon_info=None,
                match_info=h_info,
            )
        )

    total = len(sentences)
    adjusted_score = round((adjusted_points / total) * 100, 1) if total else 0.0
    raw_score = round((raw_points / total) * 100, 1) if total else 0.0

    return DetectPlagiarismResponse(
        adjusted_plagiarism_score=min(adjusted_score, 100.0),
        raw_similarity_score=min(raw_score, 100.0),
        whitelisted_canon_count=whitelisted_count,
        flagged_count=flagged_count,
        total_sentences=total,
        detected_concepts=all_concepts,
        script_stats={
            "devanagari_sentences": devanagari_sentences,
            "roman_or_mixed_sentences": total - devanagari_sentences,
        },
        findings=findings,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=True,
    )