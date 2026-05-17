"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { BookOpen, Loader2, FileText } from "lucide-react";
import { getPaper } from "@/lib/api";

export default function PaperPage() {
  const [pmid, setPmid] = useState("");
  const [paper, setPaper] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!pmid.trim()) return;
    setLoading(true);
    setPaper(null);
    try {
      const data = await getPaper(pmid.trim());
      setPaper(data);
    } catch (err: any) {
      setPaper({ error: err.message });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-full bg-background">
      <div className="px-8 py-5 border-b border-[#E7E5E4] bg-white/80 backdrop-blur-sm shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#D97757] to-[#B85C3F] flex items-center justify-center">
            <BookOpen className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-[#1C1917]">论文阅读</h1>
            <p className="text-xs text-[#78716C]">通过 PMID 获取 PubMed 论文摘要</p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto relative">
          <input
            value={pmid}
            onChange={(e) => setPmid(e.target.value)}
            placeholder="输入 PubMed ID (PMID)..."
            className="w-full pl-5 pr-14 py-3.5 bg-white border border-[#E7E5E4] rounded-2xl text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 focus:border-[#D97757] transition-all shadow-sm"
          />
          <button
            type="submit"
            disabled={loading || !pmid.trim()}
            className="absolute right-2 top-1/2 -translate-y-1/2 w-9 h-9 rounded-xl bg-gradient-to-r from-[#D97757] to-[#B85C3F] text-white flex items-center justify-center disabled:opacity-40 transition-all hover:shadow-lg hover:shadow-[#D97757]/20"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileText className="w-4 h-4" />}
          </button>
        </form>

        <AnimatePresence>
          {paper && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="max-w-3xl mx-auto mt-6"
            >
              {paper.error ? (
                <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
                  {paper.error}
                </div>
              ) : (
                <div className="bg-white border border-[#E7E5E4] rounded-2xl p-6 shadow-sm space-y-4">
                  <h2 className="text-lg font-bold text-[#1C1917] leading-snug">
                    {paper.title || "无标题"}
                  </h2>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="px-2.5 py-1 rounded-md bg-[#FFF5F0] text-[#9A4E32] font-medium border border-[#FFDDD0]">
                      PMID: {paper.pmid}
                    </span>
                    {paper.journal && (
                      <span className="px-2.5 py-1 rounded-md bg-[#F5F5F0] text-[#78716C] border border-[#E7E5E4]">
                        {paper.journal}
                      </span>
                    )}
                    {paper.year && (
                      <span className="px-2.5 py-1 rounded-md bg-[#F5F5F0] text-[#78716C] border border-[#E7E5E4]">
                        {paper.year}
                      </span>
                    )}
                  </div>
                  {paper.authors && (
                    <p className="text-sm text-[#78716C]">{paper.authors}</p>
                  )}
                  {paper.abstract ? (
                    <div className="pt-2">
                      <h3 className="text-xs font-bold text-[#A8A29E] uppercase tracking-wider mb-2">Abstract</h3>
                      <p className="text-sm text-[#44403C] leading-relaxed">{paper.abstract}</p>
                    </div>
                  ) : (
                    <p className="text-sm text-[#A8A29E] italic">无摘要</p>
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
