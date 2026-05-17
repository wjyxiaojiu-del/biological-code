import type { Metadata } from "next";
import { Inter, Noto_Sans_SC } from "next/font/google";
import "./globals.css";
import { Sidebar } from "@/components/sidebar";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

const notoSansSC = Noto_Sans_SC({
  variable: "--font-noto-sc",
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Biological Code — AI Copilot for Biological Researchers",
  description: "AI-powered research assistant for biology",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN" className={`${inter.variable} ${notoSansSC.variable} h-full`}>
      <body className="min-h-full flex bg-background font-sans antialiased">
        <Sidebar />
        <main className="flex-1 flex flex-col min-w-0 overflow-hidden ml-[240px]">
          {children}
        </main>
      </body>
    </html>
  );
}
