import type { Metadata } from "next";
import { Inter, Noto_Sans_SC } from "next/font/google";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });
const notoSc = Noto_Sans_SC({ variable: "--font-noto-sc", subsets: ["latin"], weight: ["400", "500", "700"] });

export const metadata: Metadata = {
  title: "Horticulture Code — 园艺科研AI助手",
  description: "面向蔬菜、水果、花卉的AI科研助手",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className={`${inter.variable} ${notoSc.variable} font-sans antialiased bg-cream`}>
        <header className="fixed top-0 left-0 right-0 h-11 bg-white/70 backdrop-blur-md border-b border-sage/20 z-50 flex items-center px-4">
          <a href="/" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
            <div className="w-6 h-6 rounded-md bg-gradient-to-br from-leaf to-pine flex items-center justify-center">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round"><path d="M7 18c0-4 3-7 5-7s5 3 5 7"/><path d="M12 11V4"/><path d="M9 7l3-3 3 3"/></svg>
            </div>
            <span className="text-sm font-bold text-forest tracking-tight">Horticulture Code</span>
          </a>
          <span className="ml-2 text-[11px] text-moss hidden sm:inline">园艺科研助手</span>
        </header>
        {children}
      </body>
    </html>
  );
}
