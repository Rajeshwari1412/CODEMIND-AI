import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Brain,
  Code2,
  Dna,
  GitCompareArrows,
  Lock,
  ShieldCheck,
  Terminal,
} from 'lucide-react';

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100">
      {/* Header */}
      <header className="border-b border-slate-800/80 bg-[#0b101b]/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-6xl mx-auto px-5 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center">
              <Brain className="w-4 h-4 text-indigo-400" />
            </div>
            <span className="font-semibold tracking-tight text-slate-100">CodeMind AI</span>
          </div>
          <div className="flex items-center gap-3">
            <Link
              to="/login"
              className="text-sm text-slate-300 hover:text-white px-3 py-1.5 rounded-lg"
            >
              Sign in
            </Link>
            <Link
              to="/register"
              className="text-sm font-medium bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-1.5 rounded-lg transition-colors"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-6xl mx-auto px-5 pt-16 pb-14">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 text-xs font-medium mb-6">
          <Brain className="w-3.5 h-3.5" />
          Powered by Hindsight Persistent Memory + Ruff + Bandit
        </div>
        <h1 className="text-4xl sm:text-5xl font-bold tracking-tight text-white max-w-3xl leading-[1.12]">
          Every Code Review Makes the Next One Smarter.
        </h1>
        <p className="mt-5 text-base sm:text-lg text-slate-400 max-w-2xl leading-relaxed">
          Most AI code reviewers inspect your code in isolation. CodeMind AI remembers your
          team&apos;s engineering conventions, accepted review feedback, rejected suggestions, and
          verified fixes inside isolated Hindsight memory banks.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link
            to="/register"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm transition-colors"
          >
            Launch Workspace <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            to="/login"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-slate-800/80 hover:bg-slate-800 border border-slate-700 text-slate-200 font-medium text-sm transition-colors"
          >
            Open Demo Console
          </Link>
        </div>
      </section>

      {/* Core Capabilities */}
      <section className="max-w-6xl mx-auto px-5 py-12 border-t border-slate-800/80">
        <h2 className="text-xl font-semibold text-white mb-6">
          Built for Real Engineering Teams
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {[
            {
              icon: ShieldCheck,
              title: 'Grounded Static + AI Analysis',
              desc: 'Every submission runs Ruff and Bandit in an isolated non-executing sandbox before LLM synthesis, separating verified evidence from AI estimates.',
            },
            {
              icon: GitCompareArrows,
              title: 'Memory Replay Lab',
              desc: 'Run the exact same code in Mode A (without memory) vs Mode B (with Hindsight memory) side-by-side to prove measurable convention alignment.',
            },
            {
              icon: Dna,
              title: 'Team DNA & Conflict Detector',
              desc: 'Track active conventions, versioned rule changes, recurring mistake patterns, and conflicting team decisions with human confirmation.',
            },
            {
              icon: Brain,
              title: 'Hindsight Retain, Recall & Reflect',
              desc: 'Workspace-isolated Hindsight banks preserve verified developer feedback and synthesize recurring engineering insights.',
            },
            {
              icon: Code2,
              title: 'Code, File & Git Diff Intake',
              desc: 'Paste Python snippets in Monaco Editor, upload .py files, or inspect unified Git diffs with line-level precision.',
            },
            {
              icon: Lock,
              title: 'Strict Workspace Isolation',
              desc: 'Role-based access control (Admin, Reviewer, Developer), secret redaction, audit logs, and independent Hindsight bank IDs.',
            },
          ].map((feat) => {
            const Icon = feat.icon;
            return (
              <div
                key={feat.title}
                className="p-5 rounded-xl bg-[#0f1623] border border-slate-800/90"
              >
                <div className="w-9 h-9 rounded-lg bg-indigo-500/10 border border-indigo-500/25 flex items-center justify-center mb-3.5">
                  <Icon className="w-4 h-4 text-indigo-400" />
                </div>
                <h3 className="text-sm font-semibold text-slate-100">{feat.title}</h3>
                <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">{feat.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Architecture Strip */}
      <section className="max-w-6xl mx-auto px-5 py-10 border-t border-slate-800/80">
        <div className="p-5 rounded-xl bg-[#0f1623] border border-slate-800 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Terminal className="w-5 h-5 text-indigo-400 shrink-0" />
            <div>
              <div className="text-sm font-medium text-slate-100">
                FastAPI + PostgreSQL + Hindsight + Groq + React TypeScript
              </div>
              <div className="text-xs text-slate-400 mt-0.5">
                Graceful fallback when Hindsight or LLM keys are unavailable — never fakes memory or findings.
              </div>
            </div>
          </div>
          <Link
            to="/register"
            className="text-xs font-medium text-indigo-300 hover:text-indigo-200 whitespace-nowrap"
          >
            Create Account →
          </Link>
        </div>
      </section>
    </div>
  );
}
