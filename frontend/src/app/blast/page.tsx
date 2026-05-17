"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Rocket, Loader2 } from "lucide-react";
import { runBlast } from "@/lib/api";

const programs = ["blastn", "blastp", "blastx", "tblastn", "tblastx"];
const databases = ["nt", "nr", "refseq_rna", "refseq_protein", "swissprot"];

export default function BlastPage() {
  const [sequence, setSequence] = useState("");
  const [program, setProgram] = useState("blastn");
  const [database, setDatabase] = useState("nt");
  const [maxHits, setMaxHits] = useState(10);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!sequence.trim()) return;
    setLoading(true);
    setResult(null);
    try {
      const data = await runBlast({ sequence, program, database, max_hits: maxHits });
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
            <Rocket className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-[#1C1917]">BLAST 搜索</h1>
            <p className="text-xs text-[#78716C]">序列比对搜索</p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-[#78716C] mb-1.5 block">Program</label>
              <select
                value={program}
                onChange={(e) => setProgram(e.target.value)}
                className="w-full px-3 py-2.5 bg-white border border-[#E7E5E4] rounded-xl text-sm text-[#1C1917] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 focus:border-[#D97757] shadow-sm"
              >
                {programs.map((p) => (
                  <option key={p} value={p}>{p}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-[#78716C] mb-1.5 block">Database</label>
              <select
                value={database}
                onChange={(e) => setDatabase(e.target.value)}
                className="w-full px-3 py-2.5 bg-white border border-[#E7E5E4] rounded-xl text-sm text-[#1C1917] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 focus:border-[#D97757] shadow-sm"
              >
                {databases.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="text-xs font-medium text-[#78716C] mb-1.5 block">Max Hits: {maxHits}</label>
            <input
              type="range"
              min={1}
              max={50}
              value={maxHits}
              onChange={(e) => setMaxHits(Number(e.target.value))}
              className="w-full accent-[#D97757]"
            />
          </div>

          <textarea
            value={sequence}
            onChange={(e) => setSequence(e.target.value)}
            placeholder="输入核酸或蛋白质序列..."
            rows={6}
            className="w-full px-4 py-3.5 bg-white border border-[#E7E5E4] rounded-2xl text-sm text-[#1C1917] placeholder:text-[#A8A29E] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30 focus:border-[#D97757] transition-all shadow-sm font-mono leading-relaxed resize-y"
          />

          <button
            type="submit"
            disabled={loading || !sequence.trim()}
            className="w-full py-3 rounded-xl bg-gradient-to-r from-[#D97757] to-[#B85C3F] text-white text-sm font-semibold shadow-md shadow-[#D97757]/20 hover:shadow-lg hover:shadow-[#D97757]/30 disabled:opacity-40 disabled:cursor-not-allowed transition-all flex items-center justify-center gap-2"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Rocket className="w-4 h-4" />}
            运行 BLAST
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
                  <h3 className="text-sm font-bold text-[#1C1917] mb-4">BLAST 结果</h3>
                  <pre className="text-xs text-[#44403C] bg-[#F5F5F0] rounded-xl p-4 overflow-auto max-h-[500px] font-mono leading-relaxed">
                    {JSON.stringify(result, null, 2)}
                  </pre>
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
