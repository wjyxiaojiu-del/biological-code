"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  MessageSquare,
  Search,
  BookOpen,
  Dna,
  Rocket,
  FileText,
  FlaskConical,
} from "lucide-react";
import { motion } from "framer-motion";

const navItems = [
  { href: "/chat", label: "AI 对话", icon: MessageSquare },
  { href: "/search", label: "文献检索", icon: Search },
  { href: "/paper", label: "论文阅读", icon: BookOpen },
  { href: "/sequence", label: "序列分析", icon: Dna },
  { href: "/blast", label: "BLAST", icon: Rocket },
  { href: "/parser", label: "文献解析", icon: FileText },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-[240px] min-h-screen bg-[#1C1917] text-[#FAFAF8] flex flex-col shrink-0 fixed left-0 top-0 z-50">
      {/* Logo */}
      <div className="px-6 py-7 border-b border-white/8">
        <Link href="/chat" className="flex items-center gap-3 group">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#D97757] to-[#B85C3F] flex items-center justify-center shadow-lg shadow-[#D97757]/20 group-hover:shadow-[#D97757]/40 transition-shadow">
            <FlaskConical className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight leading-tight">
              Biological
            </h1>
            <p className="text-[10px] text-[#A8A29E] font-medium tracking-widest uppercase">
              Code
            </p>
          </div>
        </Link>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-5 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const active = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`relative flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-200 ${
                active
                  ? "text-white"
                  : "text-[#A8A29E] hover:text-white hover:bg-white/5"
              }`}
            >
              {active && (
                <motion.div
                  layoutId="sidebar-active"
                  className="absolute inset-0 bg-gradient-to-r from-[#D97757]/80 to-[#B85C3F]/80 rounded-xl"
                  transition={{ type: "spring", stiffness: 300, damping: 30 }}
                />
              )}
              <span className="relative z-10">
                <Icon className="w-[18px] h-[18px]" />
              </span>
              <span className="relative z-10">{item.label}</span>
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="px-5 py-4 border-t border-white/8">
        <p className="text-[11px] text-[#78716C] leading-relaxed">
          Powered by{" "}
          <span className="text-[#D97757]">DeepSeek V4</span>
        </p>
      </div>
    </aside>
  );
}
