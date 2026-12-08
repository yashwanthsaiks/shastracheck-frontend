import React, { useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  FileSearch,
  FileUp,
  Globe,
  Loader2,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { detectPlagiarism, ingestFromFile, ingestFromUrl } from "./api";
import { SAMPLE_MANUSCRIPTS } from "./samples";
import type { AnalyzeResponse, FindingStatus, SentenceFinding } from "./types";

const STATUS_META: Record<
  FindingStatus,
  {
    label: string;
    pillClass: string;
    cardClass: string;
    dotClass: string;
  }
> = {
  whitelisted_canon: {
    label: "Whitelisted Canon",
    pillClass: "bg-emerald-100 text-emerald-800 border-emerald-200",
    cardClass: "bg-emerald-50/60 border-emerald-200 hover:border-emerald-300",
    dotClass: "bg-emerald-600",
  },
  verbatim_overlap: {
    label: "Verbatim Overlap",
    pillClass: "bg-rose-100 text-rose-800 border-rose-200",
    cardClass: "bg-rose-50/60 border-rose-200 hover:border-rose-300",
    dotClass: "bg-rose-600",
  },
  synonym_patchwriting: {
    label: "Synonym Patchwriting",
    pillClass: "bg-amber-100 text-amber-800 border-amber-200",
    cardClass: "bg-amber-50/60 border-amber-200 hover:border-amber-300",
    dotClass: "bg-amber-500",
  },
  semantic_paraphrase: {
    label: "Semantic Paraphrase",
    pillClass: "bg-orange-100 text-orange-800 border-orange-200",
    cardClass: "bg-orange-50/60 border-orange-200 hover:border-orange-300",
    dotClass: "bg-orange-500",
  },
  clean: {
    label: "Clean",
    pillClass: "bg-stone-100 text-stone-700 border-stone-200",
    cardClass: "bg-white border-stone-200 hover:border-stone-300",
    dotClass: "bg-stone-400",
  },
};

export default function App() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [manuscriptText, setManuscriptText] = useState<string>(
    SAMPLE_MANUSCRIPTS[0].text
  );
  const [articleUrl, setArticleUrl] = useState<string>("");
  const [sourceBadge, setSourceBadge] = useState<string | null>(null);
  const [includeExplanations, setIncludeExplanations] = useState<boolean>(true);
  const [statusFilter, setStatusFilter] = useState<string>("all");

  const [isIngesting, setIsIngesting] = useState<boolean>(false);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [report, setReport] = useState<AnalyzeResponse | null>(null);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);

  const handleIngestUrl = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!articleUrl.trim()) return;
    setErrorMsg(null);
    setIsIngesting(true);
    try {
      const data = await ingestFromUrl(articleUrl.trim());
      setManuscriptText(data.extracted_text);
      setSourceBadge(`URL: ${data.source_name} (${data.char_count} chars)`);
      setReport(null);
      setSelectedIndex(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Unable to ingest URL.");
    } finally {
      setIsIngesting(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErrorMsg(null);
    setIsIngesting(true);
    try {
      const data = await ingestFromFile(file);
      setManuscriptText(data.extracted_text);
      setSourceBadge(`File: ${data.source_name} (${data.char_count} chars)`);
      setReport(null);
      setSelectedIndex(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Unable to ingest file.");
    } finally {
      setIsIngesting(false);
      e.target.value = "";
    }
  };

  const handleDetectPlagiarism = async () => {
    if (manuscriptText.trim().length < 20) {
      setErrorMsg("Enter at least 20 characters of manuscript text to analyze.");
      return;
    }
    setErrorMsg(null);
    setIsAnalyzing(true);
    try {
      const res = await detectPlagiarism(manuscriptText, includeExplanations);
      setReport(res);
      const firstInteresting = res.findings.findIndex((f) => f.status !== "clean");
      setSelectedIndex(firstInteresting >= 0 ? firstInteresting : 0);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Plagiarism detection request failed."
      );
    } finally {
      setIsAnalyzing(false);
    }
  };

  const visibleFindings = useMemo(() => {
    if (!report) return [];
    if (statusFilter === "all") return report.findings;
    return report.findings.filter((f) => f.status === statusFilter);
  }, [report, statusFilter]);

  const selectedFinding: SentenceFinding | null = useMemo(() => {
    if (!report || selectedIndex === null) return null;
    return report.findings.find((f) => f.index === selectedIndex) || null;
  }, [report, selectedIndex]);

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900 flex flex-col">
      {/* Top Bar */}
      <header className="bg-white border-b border-stone-200 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-emerald-800 text-white flex items-center justify-center shadow-sm">
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-semibold text-base sm:text-lg tracking-tight text-stone-900">
                  ShastraCheck
                </h1>
                <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200">
                  Ayurvedic Integrity
                </span>
              </div>
              <p className="text-xs text-stone-500 hidden sm:block">
                Classical canon whitelist, synonym normalization &amp; live Europe PMC evidence
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {SAMPLE_MANUSCRIPTS.map((sample) => (
              <button
                key={sample.id}
                type="button"
                onClick={() => {
                  setManuscriptText(sample.text);
                  setSourceBadge(`Sample: ${sample.title}`);
                  setReport(null);
                  setSelectedIndex(null);
                  setErrorMsg(null);
                }}
                className="text-xs px-3 py-1.5 rounded-md border border-stone-200 bg-stone-50 hover:bg-stone-100 text-stone-700 font-medium transition"
                title={sample.subtitle}
              >
                Sample: {sample.title.split(" ")[0]}
              </button>
            ))}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
        {report && (
          <section className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="bg-white border border-stone-200 rounded-xl p-4">
              <div className="text-xs text-stone-500 font-medium">Adjusted Risk Score</div>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="text-2xl font-mono font-semibold text-stone-900">
                  {report.adjusted_plagiarism_score}%
                </span>
                <span className="text-xs font-mono text-stone-400">
                  raw {report.raw_similarity_score}%
                </span>
              </div>
            </div>

            <div className="bg-white border border-stone-200 rounded-xl p-4">
              <div className="text-xs text-stone-500 font-medium flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-700" />
                Whitelisted Canon
              </div>
              <div className="mt-1 text-2xl font-mono font-semibold text-emerald-700">
                {report.whitelisted_canon_count}
              </div>
            </div>

            <div className="bg-white border border-stone-200 rounded-xl p-4">
              <div className="text-xs text-stone-500 font-medium flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                Flagged Sentences
              </div>
              <div className="mt-1 text-2xl font-mono font-semibold text-amber-700">
                {report.flagged_count}
                <span className="text-sm font-normal text-stone-400">
                  {" "}
                  / {report.total_sentences}
                </span>
              </div>
            </div>

            <div className="bg-white border border-stone-200 rounded-xl p-4">
              <div className="text-xs text-stone-500 font-medium">Detected Concepts</div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {report.detected_concepts.length > 0 ? (
                  report.detected_concepts.slice(0, 4).map((c) => (
                    <span
                      key={c}
                      className="text-[11px] font-mono px-2 py-0.5 rounded bg-stone-100 text-stone-700"
                    >
                      {c.replace("concept_", "")}
                    </span>
                  ))
                ) : (
                  <span className="text-xs text-stone-400">None mapped</span>
                )}
              </div>
            </div>
          </section>
        )}

        {errorMsg && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Pane: Ingestion & Sentence Findings */}
          <div className="lg:col-span-7 space-y-4">
            <div className="bg-white border border-stone-200 rounded-xl p-4 space-y-3 shadow-xs">
              <form onSubmit={handleIngestUrl} className="flex flex-col sm:flex-row gap-2">
                <div className="relative flex-1">
                  <Globe className="w-4 h-4 text-stone-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="url"
                    value={articleUrl}
                    onChange={(e) => setArticleUrl(e.target.value)}
                    placeholder="Paste open-access article URL to ingest..."
                    className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-stone-200 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 focus:border-emerald-600"
                  />
                </div>
                <button
                  type="submit"
                  disabled={isIngesting || !articleUrl.trim()}
                  className="px-3.5 py-2 rounded-lg text-sm font-medium border border-stone-200 bg-stone-50 hover:bg-stone-100 disabled:opacity-50 flex items-center justify-center gap-1.5"
                >
                  {isIngesting ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <span>Fetch URL</span>
                  )}
                </button>
                <button
                  type="button"
                  disabled={isIngesting}
                  onClick={() => fileInputRef.current?.click()}
                  className="px-3.5 py-2 rounded-lg text-sm font-medium border border-stone-200 bg-stone-50 hover:bg-stone-100 disabled:opacity-50 flex items-center justify-center gap-1.5"
                >
                  <FileUp className="w-4 h-4 text-emerald-700" />
                  <span>Upload .txt / .docx</span>
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt,.docx,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  onChange={handleFileChange}
                  className="hidden"
                />
              </form>

              {sourceBadge && (
                <div className="text-[11px] font-mono text-stone-500 bg-stone-50 border border-stone-200/80 rounded px-2.5 py-1 inline-block">
                  {sourceBadge}
                </div>
              )}

              <textarea
                rows={8}
                value={manuscriptText}
                onChange={(e) => setManuscriptText(e.target.value)}
                placeholder="Paste Ayurvedic manuscript, shlokas, or research abstract here..."
                className="w-full rounded-lg border border-stone-200 p-3 text-sm leading-relaxed focus:outline-none focus:ring-2 focus:ring-emerald-600/20 focus:border-emerald-600"
              />

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <label className="inline-flex items-center gap-2 text-xs text-stone-600 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={includeExplanations}
                    onChange={(e) => setIncludeExplanations(e.target.checked)}
                    className="rounded border-stone-300 text-emerald-700 focus:ring-emerald-600"
                  />
                  <Sparkles className="w-3.5 h-3.5 text-emerald-700" />
                  <span>Include match explanations</span>
                </label>

                <button
                  type="button"
                  onClick={handleDetectPlagiarism}
                  disabled={isAnalyzing}
                  className="px-4 py-2 rounded-lg text-sm font-medium bg-emerald-800 hover:bg-emerald-900 text-white disabled:opacity-60 flex items-center gap-2 shadow-xs transition"
                >
                  {isAnalyzing ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Detecting Plagiarism...</span>
                    </>
                  ) : (
                    <>
                      <FileSearch className="w-4 h-4" />
                      <span>Detect Plagiarism</span>
                    </>
                  )}
                </button>
              </div>
            </div>

            {report && (
              <div className="bg-white border border-stone-200 rounded-xl p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-stone-800">
                    Sentence Findings ({visibleFindings.length})
                  </h2>
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="text-xs border border-stone-200 rounded-md px-2.5 py-1.5 bg-stone-50 text-stone-700"
                  >
                    <option value="all">All statuses</option>
                    <option value="whitelisted_canon">Whitelisted Canon</option>
                    <option value="verbatim_overlap">Verbatim Overlap</option>
                    <option value="synonym_patchwriting">Synonym Patchwriting</option>
                    <option value="semantic_paraphrase">Semantic Paraphrase</option>
                    <option value="clean">Clean</option>
                  </select>
                </div>

                <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
                  {visibleFindings.map((finding) => {
                    const meta = STATUS_META[finding.status];
                    const isSelected = finding.index === selectedIndex;
                    return (
                      <button
                        key={finding.index}
                        type="button"
                        onClick={() => setSelectedIndex(finding.index)}
                        className={`w-full text-left rounded-lg border p-3 transition ${meta.cardClass
                          } ${isSelected ? "ring-2 ring-emerald-700/40" : ""}`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-1.5">
                          <span className="inline-flex items-center gap-1.5 text-[11px] font-medium px-2 py-0.5 rounded border bg-white/80">
                            <span className={`w-2 h-2 rounded-full ${meta.dotClass}`} />
                            <span className={meta.pillClass.split(" ")[1]}>{meta.label}</span>
                          </span>
                          <span className="text-[11px] font-mono text-stone-500">
                            #{finding.index + 1} · risk {finding.risk_contribution.toFixed(2)}
                          </span>
                        </div>
                        <p className="text-sm text-stone-800 leading-relaxed">{finding.text}</p>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* Right Pane: Evidence Inspector */}
          <aside className="lg:col-span-5 bg-white border border-stone-200 rounded-xl p-5 sticky top-24 min-h-[360px]">
            <h2 className="text-sm font-semibold text-stone-800 mb-3">
              Evidence &amp; Attribution Inspector
            </h2>

            {!selectedFinding ? (
              <div className="text-sm text-stone-500 py-12 text-center space-y-2">
                <CheckCircle2 className="w-7 h-7 text-stone-300 mx-auto" />
                <p>Run a plagiarism check and select any sentence to inspect matches.</p>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="rounded-lg bg-stone-50 border border-stone-200 p-3 text-sm text-stone-800 leading-relaxed">
                  {selectedFinding.text}
                </div>

                <div>
                  <div className="text-xs font-medium text-stone-500 mb-1">Assessment</div>
                  <p className="text-sm text-stone-700 leading-relaxed">
                    {selectedFinding.explanation}
                  </p>
                </div>

                {selectedFinding.canon_info && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-3.5 space-y-2">
                    <div className="text-xs font-semibold text-emerald-900">
                      {selectedFinding.canon_info.source_title} ({selectedFinding.canon_info.score}% match)
                    </div>
                    <p className="text-xs text-emerald-950 italic leading-relaxed">
                      {selectedFinding.canon_info.source_excerpt}
                    </p>
                  </div>
                )}

                {selectedFinding.match_info &&
                  selectedFinding.match_info.match_type !== "none" && (
                    <div className="space-y-3 border-t border-stone-100 pt-3">
                      <div className="grid grid-cols-3 gap-2 text-center font-mono text-xs">
                        <div className="bg-stone-50 rounded p-2 border border-stone-200">
                          <div className="text-[10px] text-stone-400">LEXICAL</div>
                          <div className="font-semibold text-stone-800">
                            {(selectedFinding.match_info.lexical_score * 100).toFixed(0)}%
                          </div>
                        </div>
                        <div className="bg-stone-50 rounded p-2 border border-stone-200">
                          <div className="text-[10px] text-stone-400">SEMANTIC</div>
                          <div className="font-semibold text-stone-800">
                            {(selectedFinding.match_info.semantic_score * 100).toFixed(0)}%
                          </div>
                        </div>
                        <div className="bg-stone-50 rounded p-2 border border-stone-200">
                          <div className="text-[10px] text-stone-400">SYNONYM</div>
                          <div className="font-semibold text-stone-800">
                            {(selectedFinding.match_info.synonym_overlap * 100).toFixed(0)}%
                          </div>
                        </div>
                      </div>

                      {selectedFinding.match_info.matched_source && (
                        <div className="rounded-lg border border-stone-200 bg-stone-50 p-3 space-y-1.5">
                          <div className="flex items-start justify-between gap-2">
                            <span className="text-xs font-semibold text-stone-800">
                              {selectedFinding.match_info.matched_source.title}
                            </span>
                            <a
                              href={selectedFinding.match_info.matched_source.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-emerald-700 hover:text-emerald-900 shrink-0"
                              title="Open source"
                            >
                              <ExternalLink className="w-3.5 h-3.5" />
                            </a>
                          </div>
                          <p className="text-xs text-stone-600 leading-relaxed">
                            {selectedFinding.match_info.matched_source.excerpt}
                          </p>
                        </div>
                      )}
                    </div>
                  )}
              </div>
            )}
          </aside>
        </div>
      </main>
    </div>
  );
}