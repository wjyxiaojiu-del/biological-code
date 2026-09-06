"use client";

import { useState, useRef, useCallback } from "react";
import { Send, Paperclip, Loader2 } from "lucide-react";

const CHIPS = [
  { label: "🍅 番茄栽培", q: "番茄的最佳生长温度和土壤pH是多少？" },
  { label: "🥬 白菜病害", q: "白菜霜霉病的防治方法有哪些？" },
  { label: "🧬 序列分析", q: "帮我分析一下基因序列的GC含量和ORF" },
  { label: "📚 文献检索", q: "搜索关于CRISPR在园艺作物中的应用的研究" },
];

export default function ChatInput({ onSend, loading }: {
  onSend: (text: string, file?: File) => void; loading: boolean;
}) {
  const [input, setInput] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const submit = () => {
    const txt = input.trim();
    if (!txt && !file) return;
    onSend(txt || `请解析这份文件：${file!.name}`, file || undefined);
    setInput(""); setFile(null);
  };

  const handleFile = useCallback((f: File) => {
    if (f.name.endsWith(".pdf") || f.name.endsWith(".caj")) setFile(f);
  }, []);

  return (
    <div className="border-t border-sage/15 bg-white/90 backdrop-blur-sm">
      {file && (
        <div className="px-4 pt-2">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-leaf/5 border border-leaf/20 text-xs text-leaf">
            <Paperclip className="w-3 h-3" /> {file.name}
            <button onClick={() => setFile(null)} className="ml-1 text-moss hover:text-forest">&times;</button>
          </div>
        </div>
      )}
      {!loading && !file && (
        <div className="px-4 pt-2 flex gap-1.5 overflow-x-auto pb-1">
          {CHIPS.map(c => (
            <button key={c.label} onClick={() => onSend(c.q)}
              className="shrink-0 px-3 py-1 text-[11px] rounded-full bg-sage/10 text-moss hover:bg-sage/20 hover:text-forest transition-colors border border-sage/20">
              {c.label}
            </button>
          ))}
        </div>
      )}
      <div className={`px-4 py-3 ${dragOver ? "bg-leaf/5" : ""}`}
        onDragOver={e => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={e => { e.preventDefault(); setDragOver(false); e.dataTransfer.files?.[0] && handleFile(e.dataTransfer.files[0]); }}>
        <div className="max-w-3xl mx-auto flex items-end gap-2 bg-sand/50 rounded-2xl border border-sage/20 px-4 py-2.5 focus-within:border-leaf/40 focus-within:bg-warm-white transition-all">
          <button onClick={() => fileRef.current?.click()} className="shrink-0 p-1 text-moss hover:text-leaf" title="上传 PDF/CAJ">
            <Paperclip className="w-4 h-4" />
          </button>
          <input ref={fileRef} type="file" accept=".pdf,.caj" onChange={e => e.target.files?.[0] && handleFile(e.target.files[0])} className="hidden" />
          <input
            type="text" value={input} onChange={e => setInput(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
            placeholder={file ? "描述你想怎么分析这份文件..." : "输入研究问题，如：白菜霜霉病的防治方法..."}
            className="flex-1 bg-transparent text-sm text-forest placeholder:text-moss/40 outline-none min-w-0"
            disabled={loading}
          />
          <button onClick={submit} disabled={loading || (!input.trim() && !file)}
            className="shrink-0 w-8 h-8 flex items-center justify-center rounded-lg bg-leaf text-white hover:bg-pine transition-colors disabled:opacity-30 disabled:cursor-not-allowed">
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          </button>
        </div>
        <p className="text-center text-[10px] text-moss/30 mt-1.5">支持拖拽上传 PDF / CAJ，或直接输入问题</p>
      </div>
    </div>
  );
}
