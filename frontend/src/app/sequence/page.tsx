"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Dna, Loader2, DnaIcon } from "lucide-react";
import { analyzeSequence } from "@/lib/api";

export default function SequencePage() {
  const [sequence, setSequence] = useState("");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!sequence.trim()) return;
    setLoading(true);
    setResult(null);
    try {
      const data = await analyzeSequence({ sequence });
      setResult(data);
    } catch (err: any) {
      setResult({ error: err.message });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-full bg-background">
      <div className="px-8 py-5 border-b border-[#E7E5E4] bg-white/80 backdrop-blur-sm shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#D97757] to-[#B85C3F] flex items-center justify-center">
            <Dna className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-[#1C1917]">序列分析</h1>
            <p className="text-xs text-[#78716C]">分析 FASTA 序列的长度、GC 含量、翻译等</p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto space-y-4">
          <textarea
            value={sequence}
            onChange={(e) => setSequence(e.target.value)}
            placeholder=">sequence_name\nATGCGATCGATCGATCG..."
            rows={8}
            className="w-full px-4 py-3.5 bg-white border border-[#E7E5E4] rounded-2xl text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 focus:border-[#D97757] transition-all shadow-sm font-mono leading-relaxed resize-y"
          />
          <button
            type="submit"
            disabled={loading || !sequence.trim()}
            className="w-full py-3 rounded-xl bg-gradient-to-r from-[#D97757] to-[#B85C3F] text-white text-sm font-semibold shadow-md shadow-[#D97757]/20 hover:shadow-lg hover:shadow-[#D97757]/30 disabled:opacity-40 disabled:cursor-not-allowed transition-all flex items-center justify-center gap-2"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <DnaIcon className="w-4 h-4" />}
            分析序列
          </button>
        </form>

        <AnimatePresence>
          {result && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="max-w-3xl mx-auto mt-6"
            >
              {result.error ? (
                <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
                  {result.error}
                </div>
              ) : (
                <div className="bg-white border border-[#E7E5E4] rounded-2xl p-6 shadow-sm">
                  <h3 className="text-sm font-bold text-[#1C1917] mb-4">分析结果</h3>
                  <div className="grid grid-cols-2 gap-3">
                    {Object.entries(result).map(([key, val]) => (
                      <div
                        key={key}
                        className="px-4 py-3 rounded-xl bg-[#F5F5F0] border border-[#E7E5E4]"
                      >
                        <p className="text-[11px] text-[#A8A29E] uppercase tracking-wider font-medium">{key}</p>
                        <p className="text-sm font-semibold text-[#44403C] mt-1">
                          {typeof val === "object" ? JSON.stringify(val) : String(val)}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
