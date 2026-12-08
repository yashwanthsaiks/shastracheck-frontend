import type { AnalyzeResponse } from "./types";

export interface IngestResponse {
    source_type: string;
    source_name: string;
    char_count: number;
    extracted_text: string;
}

const API_BASE =
    (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") ||
    "http://127.0.0.1:8000";

export async function ingestFromUrl(url: string): Promise<IngestResponse> {
    const formData = new FormData();
    formData.append("url", url);

    const res = await fetch(`${API_BASE}/ingest`, {
        method: "POST",
        body: formData,
    });

    if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Failed to ingest URL (${res.status})`);
    }

    return res.json();
}

export async function ingestFromFile(file: File): Promise<IngestResponse> {
    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`${API_BASE}/ingest`, {
        method: "POST",
        body: formData,
    });

    if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Failed to ingest file (${res.status})`);
    }

    return res.json();
}

export async function detectPlagiarism(
    text: string,
    includeExplanations = true
): Promise<AnalyzeResponse> {
    const res = await fetch(`${API_BASE}/detect-plagiarism`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            text,
            include_explanations: includeExplanations,
        }),
    });

    if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Plagiarism check failed (${res.status})`);
    }

    return res.json();
}