import "./globals.css";
import React from "react";
import Link from "next/link";
import { ShieldCheck, ShieldAlert, BookOpen, KeyRound, Terminal } from "lucide-react";
import { AgentProvider } from "../context/AgentContext";

export const metadata = {
  title: "ArmorIQ Guardrails Agent Panel",
  description: "Enterprise runtime guardrails and tamper-evident audit system for AI agents.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="bg-bg-primary text-text-primary min-h-screen flex flex-col font-sans">
        {/* Navigation Header */}
        <header className="bg-bg-surface border-b border-bg-border px-6 py-3.5 flex justify-between items-center z-10 sticky top-0">
          <div className="flex items-center gap-3">
            <div className="bg-accent-blueGlow border border-accent-blue/40 p-1.5 rounded-lg flex items-center justify-center text-accent-blue">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <span className="text-base font-extrabold tracking-tight text-text-primary">
                Armor<span className="text-accent-blue">IQ</span>
              </span>
              <span className="ml-2 px-1.5 py-0.5 text-[9px] uppercase font-mono tracking-wider font-semibold border border-decision-signed/20 bg-decision-signedBg text-decision-signed rounded">
                v1.0.0 (SECURE)
              </span>
            </div>
          </div>

          <nav className="flex items-center gap-1">
            <Link
              href="/"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-bold font-mono uppercase text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition"
            >
              <Terminal className="w-3.5 h-3.5" />
              War Room
            </Link>
            <Link
              href="/policy"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-bold font-mono uppercase text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition"
            >
              <BookOpen className="w-3.5 h-3.5" />
              Policies
            </Link>
            <Link
              href="/approvals"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-bold font-mono uppercase text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition"
            >
              <ShieldAlert className="w-3.5 h-3.5" />
              Approvals
            </Link>
            <Link
              href="/audit"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-bold font-mono uppercase text-text-secondary hover:text-text-primary hover:bg-bg-elevated transition"
            >
              <KeyRound className="w-3.5 h-3.5" />
              Audits
            </Link>
          </nav>
        </header>

        {/* Workspace Body */}
        <main className="flex-1 flex flex-col p-6 overflow-hidden">
          <AgentProvider>{children}</AgentProvider>
        </main>
      </body>
    </html>
  );
}
