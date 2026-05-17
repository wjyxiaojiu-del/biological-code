"use client";

import { useState, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { FileText, Upload, Loader2, FileUp } from "lucide-react";
import { parsePaper } from "@/lib/api";

export default function ParserPage() {
  const [dragActive, setDragActive] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [fileName, setFileName] = useState("");

  async function handleFile(file: File) {
    if (!file) return;
    setFileName(file.name);
    setLoading(true);
    setResult(null);
    try {
      const data = await parsePaper(file);
      setResult(data);
    } catch (err: any) {
      setResult({ error: err.message });
    } finally {
      setLoading(false);
    }
  }

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  }, []);

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    if (e.target.files && e.target.files[0]) {
      handleFile(e.target.files[0]);
    }
  }

  return (
    <div className="flex flex-col h-full bg-background">
      <div className="px-8 py-5 border-b border-[#E7E5E4] bg-white/80 backdrop-blur-sm shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#D97757] to-[#B85C3F] flex items-center justify-center">
            <FileText className="w-4 h-4 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-[#1C1917]">文献解析</h1>
            <p className="text-xs text-[#78716C]">上传 PDF 或 CAJ 文献，提取实验过程和关键信息</p>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        <div className="max-w-3xl mx-auto">
          <label
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            className={`flex flex-col items-center justify-center w-full h-48 rounded-2xl border-2 border-dashed cursor-pointer transition-all ${
              dragActive
                ? "border-[#D97757] bg-[#FFF5F0]"
                : "border-[#D6D3D1] bg-white hover:border-[#D97757] hover:bg-[#FAFAF8]"
            }`}
          >
            <div className="flex flex-col items-center justify-center pt-5 pb-6">
              <div className={`w-12 h-12 rounded-xl flex items-center justify-center mb-3 transition-colors ${
                dragActive ? "bg-[#FFDDD0]" : "bg-[#F5F5F0]"
              }`}>
                <Upload className={`w-6 h-6 ${dragActive ? "text-[#D97757]" : "text-[#A8A29E]"}`} />
              </div>
              <p className="text-sm text-[#44403C] font-medium">
                {dragActive ? "松开以上传文件" : "点击或拖拽上传文献"}
              </p>
              <p className="text-xs text-[#A8A29E] mt-1">支持 PDF、CAJ 格式</p>
            </div>
            <input type="file" className="hidden" accept=".pdf,.caj" onChange={handleChange} />
          </label>

          {fileName && !result && !loading && (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-3 flex items-center gap-2 text-sm text-[#44403C] bg-white border border-[#E7E5E4] rounded-xl px-4 py-2.5 shadow-sm"
            >
              <FileUp className="w-4 h-4 text-[#D97757]" />
              {fileName}
            </motion.div>
          )}

          {loading && (
            <div className="mt-6 flex items-center justify-center gap-2 text-sm text-[#78716C]">
              <Loader2 className="w-4 h-4 animate-spin text-[#D97757]" />
              正在解析文献...
            </div>
          )}

          <AnimatePresence>
            {result && (
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                className="mt-6"
              >
                {result.error ? (
                  <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
                    {result.error}
                  </div>
                ) : (
                  <div className="bg-white border border-[#E7E5E4] rounded-2xl p-6 shadow-sm space-y-4">
                    <h3 className="text-sm font-bold text-[#1C1917]">解析结果</h3>
                    {result.title && (
                      <div>
                        <p className="text-[11px] text-[#A8A29E] uppercase tracking-wider font-medium">标题</p>
                        <p className="text-sm text-[#44403C] mt-1 font-medium">{result.title}</p>
                      </div>
                    )}
                    {result.abstract && (
                      <div>
                        <p className="text-[11px] text-[#A8A29E] uppercase tracking-wider font-medium">摘要</p>
                        <p className="text-sm text-[#44403C] mt-1 leading-relaxed">{result.abstract}</p>
                      </div>
                    )}
                    {result.methods && (
                      <div>
                        <p className="text-[11px] text-[#A8A29E] uppercase tracking-wider font-medium">实验方法</p>
                        <p className="text-sm text-[#44403C] mt-1 leading-relaxed">{result.methods}</p>
                      </div>
                    )}
                    {result.keywords && (
                      <div className="flex flex-wrap gap-2">
                        {result.keywords.map((kw: string, i: number) => (
                          <span key={i} className="px-2.5 py-1 rounded-md bg-[#FFF5F0] text-[#9A4E32] text-xs font-medium border border-[#FFDDD0]">
                            {kw}
                          </span>
                        ))}
                      </div>
                    )}
                    <pre className="text-xs text-[#44403C] bg-[#F5F5F0] rounded-xl p-4 overflow-auto max-h-[400px] font-mono leading-relaxed">
                      {JSON.stringify(result, null, 2)}
                    </pre>
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
