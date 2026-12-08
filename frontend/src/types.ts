export type FindingStatus =
    | "whitelisted_canon"
    | "verbatim_overlap"
    | "synonym_patchwriting"
    | "semantic_paraphrase"
    | "clean";

export interface MatchedSource {
    title: string;
    url: string;
    excerpt: string;
}

export interface CanonInfo {
    is_whitelisted: boolean;
    score: number;
    source_id: string;
    source_title: string;
    source_excerpt: string;
    has_explicit_citation: boolean;
    reason: string;
}

export interface MatchInfo {
    match_type: string;
    combined_score: number;
    lexical_score: number;
    semantic_score: number;
    synonym_overlap: number;
    matched_concepts?: string[];
    matched_source?: MatchedSource | null;
    query_used?: string;
}

export interface SentenceFinding {
    index: number;
    text: string;
    status: FindingStatus;
    risk_contribution: number;
    explanation: string;
    canon_info?: CanonInfo | null;
    match_info?: MatchInfo | null;
}

export interface AnalyzeResponse {
    adjusted_plagiarism_score: number;
    raw_similarity_score: number;
    whitelisted_canon_count: number;
    flagged_count: number;
    total_sentences: number;
    detected_concepts: string[];
    script_stats: {
        devanagari_sentences: number;
        roman_or_mixed_sentences: number;
    };
    findings: SentenceFinding[];
}

export interface FetchUrlResponse {
    url: string;
    char_count: number;
    text: string;
}