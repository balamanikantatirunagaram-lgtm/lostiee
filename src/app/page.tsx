import Link from "next/link";
import {
  ArrowRight,
  BellRing,
  Bot,
  CheckCircle2,
  Eye,
  Lock,
  MapPin,
  Search,
  ShieldCheck,
} from "lucide-react";
import { Card } from "@/components/ui/Card";

const AGENTS = [
  {
    name: "Object Detection Agent",
    desc: "Extracts visual attributes, dominant colors, and 512-d embeddings from uploaded photos.",
    icon: Eye,
  },
  {
    name: "Intelligent Matching Agent",
    desc: "Ranks candidate pairs using weighted vector, description, location, time, and category signals.",
    icon: Search,
  },
  {
    name: "Context Investigation Agent",
    desc: "Correlates campus buildings, walking distances, and temporal recovery windows.",
    icon: MapPin,
  },
  {
    name: "Ownership Verification Agent",
    desc: "Generates private, non-public ownership questions without exposing identifying details.",
    icon: Lock,
  },
  {
    name: "Notification Agent",
    desc: "Dispatches deduplicated match alerts and flags suspicious claims for campus security.",
    icon: BellRing,
  },
  {
    name: "Recovery Coordination Agent",
    desc: "Coordinates dual-confirmed handovers through Campus Security desks.",
    icon: CheckCircle2,
  },
];

export default function LandingPage() {
  return (
    <div className="space-y-12">
      {/* Hero */}
      <section className="bg-white border border-slate-200 rounded-2xl p-8 sm:p-12 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
        <div className="max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-50 text-blue-700 text-xs font-medium border border-blue-100">
            <Bot className="w-3.5 h-3.5" />
            LangGraph 6-Agent Investigation Engine
          </div>
          <h1 className="text-3xl sm:text-5xl font-semibold tracking-tight text-slate-900 leading-tight">
            Autonomous AI investigation for campus lost &amp; found.
          </h1>
          <p className="text-base sm:text-lg text-slate-600 leading-relaxed">
            The Lost &amp; Found Detective connects lost belongings with found-item submissions using
            computer vision embeddings, spatial-temporal campus context, and privacy-preserving
            ownership verification.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              href="/report-lost"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 transition-colors"
            >
              Report a Lost Item
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="/report-found"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-white border border-slate-300 text-slate-800 text-sm font-medium hover:bg-slate-50 transition-colors"
            >
              Report a Found Item
            </Link>
            <Link
              href="/investigations"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-slate-100 text-slate-800 text-sm font-medium hover:bg-slate-200 transition-colors"
            >
              Open AI Detective Console
            </Link>
          </div>
        </div>
      </section>

      {/* Weighted Scoring Formula */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-6 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900">
              Six-Agent Collaborative Investigation Pipeline
            </h2>
            <span className="text-xs font-medium text-slate-500">Orchestrated via LangGraph</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {AGENTS.map((agent, idx) => {
              const Icon = agent.icon;
              return (
                <div
                  key={agent.name}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/60 space-y-1.5"
                >
                  <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <span className="w-6 h-6 rounded-md bg-blue-100 text-blue-700 flex items-center justify-center text-xs">
                      {idx + 1}
                    </span>
                    <Icon className="w-4 h-4 text-blue-600" />
                    {agent.name}
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed">{agent.desc}</p>
                </div>
              );
            })}
          </div>
        </Card>

        <Card className="p-6 space-y-5">
          <div className="flex items-center gap-2 text-slate-900 font-semibold">
            <ShieldCheck className="w-5 h-5 text-blue-600" />
            Intelligent Matching Engine
          </div>
          <p className="text-xs text-slate-600 leading-relaxed">
            Every candidate pair is scored on a 0–100 scale. Similarity scores guide triage and never
            replace human-verified ownership.
          </p>
          <div className="space-y-2.5 text-sm">
            {[
              { label: "Image Similarity", pct: "40%" },
              { label: "Description Similarity", pct: "25%" },
              { label: "Location Proximity", pct: "15%" },
              { label: "Time Proximity", pct: "15%" },
              { label: "Category Compatibility", pct: "5%" },
            ].map((row) => (
              <div key={row.label} className="flex items-center justify-between py-1.5 border-b border-slate-100 last:border-0">
                <span className="text-slate-700">{row.label}</span>
                <span className="font-semibold text-slate-900 tabular-nums">{row.pct}</span>
              </div>
            ))}
          </div>
          <div className="pt-2 space-y-1 text-xs text-slate-500">
            <div>85–100: Strong potential match</div>
            <div>70–84: Possible match</div>
            <div>50–69: Weak match</div>
            <div>Below 50: Silent monitoring</div>
          </div>
        </Card>
      </section>
    </div>
  );
}
