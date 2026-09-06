"use client";

import { LiteratureCard, CropCard, SequenceCard, type CardData } from "./ResultCards";
import { Sprout, User } from "lucide-react";

export default function ChatMessage({ role, content, cards }: {
  role: "user" | "assistant"; content: string; cards?: CardData[];
}) {
  return (
    <div className={`msg-enter flex gap-3 px-4 py-3 max-w-3xl mx-auto w-full ${role === "user" ? "flex-row-reverse" : ""}`}>
      <div className={`shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-white text-[10px] ${
        role === "user" ? "bg-leaf" : "bg-gradient-to-br from-leaf to-pine"
      }`}>
        {role === "user" ? <User className="w-3.5 h-3.5" /> : <Sprout className="w-3.5 h-3.5" />}
      </div>
      <div className={`min-w-0 ${role === "user" ? "items-end" : "items-start"} flex flex-col gap-2`}>
        <div className={`rounded-xl px-3.5 py-2.5 text-sm leading-relaxed ${
          role === "user"
            ? "bg-leaf text-white rounded-br-sm"
            : "bg-warm-white border border-sage/15 text-forest rounded-bl-sm shadow-sm"
        }`}>
          {content.split("\n").map((line, i) => (
            <p key={i} className={line ? "min-h-[1.25em]" : "h-2"}>{line}</p>
          ))}
        </div>
        {cards && cards.length > 0 && (
          <div className="flex flex-col gap-2 w-full max-w-md">
            {cards.map((card, i) => {
              switch (card.type) {
                case "literature": return <LiteratureCard key={i} data={card.data as any} />;
                case "crop": return <CropCard key={i} data={card.data as any} />;
                case "sequence": return <SequenceCard key={i} data={card.data as any} />;
                default: return null;
              }
            })}
          </div>
        )}
      </div>
    </div>
  );
}
