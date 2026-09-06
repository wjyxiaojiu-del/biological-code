"use client";

import { FileText, ExternalLink, Thermometer, FlaskConical, Clock, Dna } from "lucide-react";

// ─── Types ────────────────────────────────────────────
export interface LiteratureData {
  pmid: string; title: string; journal?: string; year?: string;
  authors?: string[]; abstract?: string;
}
export interface CropData {
  emoji: string; name_cn: string; species: string; family: string;
  growth_temp: string; soil_ph: string; diseases: string[]; period: string;
}
export interface SequenceData {
  name: string; length: number; gc_content: number; orfs: number; translation?: string;
}
export interface CardData {
  type: "literature" | "crop" | "sequence";
  data: LiteratureData | CropData | SequenceData;
}

// ─── Literature Card ───────────────────────────────────
export function LiteratureCard({ data }: { data: LiteratureData }) {
  return (
    <a href={`https://pubmed.ncbi.nlm.nih.gov/${data.pmid}`} target="_blank" rel="noopener"
      className="grow-border block rounded-xl bg-white p-3.5 hover:shadow-md hover:shadow-leaf/5 transition-all group">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5 mb-1">
            <FileText className="w-3 h-3 text-leaf shrink-0" />
            <span className="text-[10px] font-medium text-moss uppercase tracking-wider">
              {data.journal || "Journal"} {data.year && `· ${data.year}`}
            </span>
          </div>
          <h4 className="text-[13px] font-semibold text-forest leading-snug group-hover:text-leaf transition-colors line-clamp-2">
            {data.title}
          </h4>
          {data.authors && (
            <p className="text-[11px] text-moss/70 mt-1 truncate">
              {Array.isArray(data.authors) ? data.authors.slice(0, 3).join(", ") : data.authors}
              {Array.isArray(data.authors) && data.authors.length > 3 ? " et al." : ""}
            </p>
          )}
          {data.abstract && (
            <p className="text-[11px] text-moss/80 mt-1.5 line-clamp-2 leading-relaxed">{data.abstract}</p>
          )}
        </div>
        <ExternalLink className="w-3 h-3 text-sage shrink-0 mt-0.5 opacity-0 group-hover:opacity-100 transition-opacity" />
      </div>
      <div className="mt-2 pt-2 border-t border-sage/15">
        <span className="text-[10px] font-mono text-moss/50">PMID: {data.pmid}</span>
      </div>
    </a>
  );
}

// ─── Crop Card ─────────────────────────────────────────
export function CropCard({ data }: { data: CropData }) {
  return (
    <div className="grow-border rounded-xl bg-white p-3.5">
      <div className="flex items-center gap-3 mb-2.5">
        <span className="text-2xl">{data.emoji}</span>
        <div>
          <h4 className="text-[13px] font-bold text-forest">{data.name_cn}</h4>
          <p className="text-[10px] text-moss italic">{data.species}</p>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <div className="flex items-center gap-1.5 text-[11px] text-forest/70">
          <Thermometer className="w-3 h-3 text-soft-red" /> 适温 {data.growth_temp}
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-forest/70">
          <FlaskConical className="w-3 h-3 text-sky" /> pH {data.soil_ph}
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-forest/70">
          <Clock className="w-3 h-3 text-gold" /> {data.period}
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-moss/60">{data.family}</div>
      </div>
      {data.diseases.length > 0 && (
        <div className="mt-2 pt-2 border-t border-sage/15 flex flex-wrap gap-1">
          {data.diseases.map(d => (
            <span key={d} className="text-[10px] px-2 py-0.5 rounded-full bg-sand text-forest/80 border border-sage/20">{d}</span>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Sequence Card ─────────────────────────────────────
export function SequenceCard({ data }: { data: SequenceData }) {
  const gc = (data.gc_content * 100).toFixed(1);
  return (
    <div className="grow-border rounded-xl bg-white p-3.5">
      <div className="flex items-center gap-2 mb-2.5">
        <Dna className="w-4 h-4 text-leaf" />
        <h4 className="text-[13px] font-bold text-forest">{data.name}</h4>
      </div>
      <div className="grid grid-cols-3 gap-3 text-center mb-2.5">
        <div><div className="text-sm font-bold text-forest">{data.length.toLocaleString()}</div><div className="text-[10px] text-moss mt-0.5">bp</div></div>
        <div><div className="text-sm font-bold text-forest">{gc}%</div><div className="text-[10px] text-moss mt-0.5">GC含量</div></div>
        <div><div className="text-sm font-bold text-forest">{data.orfs}</div><div className="text-[10px] text-moss mt-0.5">ORF</div></div>
      </div>
      <div className="h-1.5 rounded-full bg-sand overflow-hidden">
        <div className="h-full rounded-full bg-gradient-to-r from-leaf to-pine" style={{ width: `${Math.min(Number(gc), 100)}%` }} />
      </div>
      {data.translation && (
        <p className="text-[10px] font-mono text-forest/70 bg-sand/50 rounded p-1.5 mt-2 break-all">
          {data.translation.slice(0, 60)}{data.translation.length > 60 ? "..." : ""}
        </p>
      )}
    </div>
  );
}
