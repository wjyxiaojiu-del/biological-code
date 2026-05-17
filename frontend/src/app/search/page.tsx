"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Search, Loader2, ExternalLink, Database } from "lucide-react";
import { searchDatabase } from "@/lib/api";

const sources = ["PubMed", "UniProt", "KEGG", "BLAST"];

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("PubMed");
  const [results, setResults] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setResults(null);
    try {
      const data = await searchDatabase({ query, source });
      setResults(data);
    } catch (err: any) {
      setResults({ error: err.message });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-full bg-background">
      <div className="px-8 py-5 border-b border-[#E7E5E4] bg-white/80 backdrop-blur-sm shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#D97757] to-[#B85C3F] flex items-center justify-center">
            <Database className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-[#1C1917]">文献检索</h1>
            <p className="text-xs text-[#78716C]">搜索 PubMed、UniProt、KEGG 等数据库</p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto space-y-4">
          <div className="flex gap-2">
            {sources.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSource(s)}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                  source === s
                    ? "bg-gradient-to-r from-[#D97757] to-[#B85C3F] text-white shadow-md shadow-[#D97757]/20"
                    : "bg-white text-[#78716C] border border-[#E7E5E4] hover:border-[#D97757]"
                }`}
              >
                {s}
              </button>
            ))}
          </div>

          <div className="relative">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={`在 ${source} 中搜索...`}
              className="w-full pl-5 pr-14 py-3.5 bg-white border border-[#E7E5E4] rounded-2xl text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 focus:border-[#D97757] transition-all shadow-sm"
            />
            <button
              type="submit"
              disabled={loading || !query.trim()}
              className="absolute right-2 top-1/2 -translate-y-1/2 w-9 h-9 rounded-xl bg-gradient-to-r from-[#D97757] to-[#B85C3F] text-white flex items-center justify-center disabled:opacity-40 transition-all hover:shadow-lg hover:shadow-[#D97757]/20"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            </button>
          </div>
        </form>

        <AnimatePresence>
          {results && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="max-w-3xl mx-auto mt-6"
            >
              {results.error ? (
                <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
                  {results.error}
                </div>
              ) : (
                <div className="space-y-3">
                  {results.articles?.map((article: any, i: number) => (
                    <div
                      key={i}
                      className="bg-white border border-[#E7E5E4] rounded-xl p-5 shadow-sm hover:shadow-md transition-shadow"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <h3 className="text-sm font-bold text-[#1C1917] leading-snug">
                          {article.title}
                        </h3>
                        <a
                          href={`https://pubmed.ncbi.nlm.nih.gov/${article.pmid}/`}
                          target="_blank"
                          rel="noreferrer"
                          className="shrink-0 text-[#D97757] hover:text-[#B85C3F]"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      </div>
                      <p className="text-xs text-[#78716C] mt-2">{article.authors}</p>
                      <p className="text-xs text-[#A8A29E] mt-1">{article.journal}</p>
                      <p className="text-sm text-[#44403C] mt-3 leading-relaxed line-clamp-3">
                        {article.abstract}
                      </p>
                    </div>
                  ))}
                  {results.entries?.map((entry: any, i: number) => (
                    <div
                      key={i}
                      className="bg-white border border-[#E7E5E4] rounded-xl p-5 shadow-sm"
                    >
                      <h3 className="text-sm font-bold text-[#1C1917]">{entry.id}</h3>
                      <p className="text-sm text-[#44403C] mt-1">{entry.description}</p>
                    </div>
                  ))}
                  {!results.articles && !results.entries && (
                    <pre className="bg-white border border-[#E7E5E4] rounded-xl p-5 text-xs text-[#44403C] overflow-auto shadow-sm">
                      {JSON.stringify(results, null, 2)}
                    </pre>
                  )}
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
