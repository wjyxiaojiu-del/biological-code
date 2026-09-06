"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Sprout } from "lucide-react";
import { sendChat, parsePaper, type ChatMessage as APIMsg } from "@/lib/api";
import ChatMessage from "@/components/ChatMessage";
import ChatInput from "@/components/ChatInput";
import type { CardData } from "@/components/ResultCards";

interface Msg { role: "user" | "assistant"; content: string; cards?: CardData[]; }

export default function Home() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [loading, setLoading] = useState(false);
  const [started, setStarted] = useState(false);
  const [streaming, setStreaming] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => { scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" }); }, [msgs, streaming]);

  async function handleSend(text: string, file?: File) {
    setStarted(true);
    const userMsg: Msg = { role: "user", content: text };
    setMsgs(p => [...p, userMsg]);
    setLoading(true);

    try {
      // File upload path
      if (file) {
        const parsed = await parsePaper(file);
        if (parsed.error) {
          setMsgs(p => [...p, { role: "assistant", content: `\u274c 文件解析失败：${parsed.error}` }]);
        } else {
          const lines: string[] = [];
          if (parsed.title) lines.push(`**${parsed.title}**`);
          if (parsed.authors?.length) lines.push(`${parsed.authors.join(", ")}`);
          if (parsed.doi) lines.push(`DOI: ${parsed.doi}`);
          if (parsed.page_count) lines.push(`${parsed.page_count} 页`);
          if (parsed.abstract) lines.push(`\n${parsed.abstract.slice(0, 600)}${parsed.abstract.length > 600 ? "…" : ""}`);
          if (parsed.llm_analysis?.abstract_summary) lines.push(`\n**AI 分析**\n${parsed.llm_analysis.abstract_summary}`);
          setMsgs(p => [...p, { role: "assistant", content: lines.join("\n") }]);
        }
        setLoading(false);
        return;
      }

      // Chat path
      const history: APIMsg[] = msgs.map(m => ({ role: m.role, content: m.content }));
      const res = await sendChat({ message: text, history });
      setMsgs(p => [...p, { role: "assistant", content: res.response }]);
    } catch (err: any) {
      setMsgs(p => [...p, { role: "assistant", content: `\u274c 请求失败：${err?.message || err}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-screen pt-11">
      <div ref={scrollRef} className="flex-1 overflow-y-auto">
        {!started ? (
          <div className="flex flex-col items-center justify-center h-full px-4 pb-20">
            <div className="flex flex-col items-center gap-3 mb-8">
              <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-leaf to-pine flex items-center justify-center shadow-lg shadow-leaf/20">
                <Sprout className="w-8 h-8 text-white" />
              </div>
              <h1 className="text-2xl font-bold text-forest tracking-tight">Horticulture Code</h1>
              <p className="text-sm text-moss">园艺科研 AI 助手 · 蔬菜 · 水果 · 花卉</p>
            </div>
            <p className="text-sm text-moss/60 max-w-md text-center leading-relaxed">
              可以帮你检索文献、分析序列、查询作物信息、解析论文。<br />
              在下方输入研究问题，或拖拽 PDF / CAJ 文件直接解析。
            </p>
          </div>
        ) : (
          <div className="py-4">
            {msgs.map((m, i) => <ChatMessage key={i} {...m} />)}
            {loading && (
              <div className="flex items-center gap-2 px-4 py-3 max-w-3xl mx-auto">
                <div className="w-7 h-7 rounded-full bg-gradient-to-br from-leaf to-pine flex items-center justify-center">
                  <Sprout className="w-3.5 h-3.5 text-white" />
                </div>
                <div className="flex gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-leaf animate-bounce" style={{ animationDelay: "0ms" }} />
                  <span className="w-1.5 h-1.5 rounded-full bg-leaf animate-bounce" style={{ animationDelay: "150ms" }} />
                  <span className="w-1.5 h-1.5 rounded-full bg-leaf animate-bounce" style={{ animationDelay: "300ms" }} />
                </div>
              </div>
            )}
          </div>
        )}
      </div>
      <ChatInput onSend={handleSend} loading={loading} />
    </div>
  );
}
