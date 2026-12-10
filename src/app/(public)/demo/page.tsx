import type { Metadata } from "next";
import { ArrowRight } from "lucide-react";
import { DEMO_CASES, DEMO_STAGES, type DemoStage } from "@/lib/demo-cases";

export const metadata: Metadata = { title: "Explore sample cases | Lost & Found Detective" };

export default function DemoPage() {
  const groups = Object.entries(DEMO_STAGES).map(([stage, label]) => ({
    stage, label, cases: DEMO_CASES.filter((sample) => sample.stage === (stage as DemoStage)),
  }));

  return (
    <div className="space-y-10">
      <header className="max-w-2xl space-y-3">
        <p className="text-sm font-semibold text-blue-800">Read-only demo</p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Explore {DEMO_CASES.length} sample cases</h1>
        <p className="text-sm leading-relaxed text-slate-700 sm:text-base">
          Walk through fictional campus reports from possible match to staffed pickup. Each case shows the clues and who can act next.
        </p>
      </header>
      <nav aria-label="Jump to case stage">
        <ul className="flex flex-wrap gap-2">
          {groups.map(({ stage, label, cases }) => (
            <li key={stage}>
              <a href={`#${stage}`} className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-sm font-medium text-slate-800 hover:border-blue-600">
                {label} <span className="text-slate-600">({cases.length})</span>
              </a>
            </li>
          ))}
        </ul>
      </nav>
      {groups.map(({ stage, label, cases }) => (
        <section key={stage} id={stage} aria-labelledby={`stage-${stage}`} className="scroll-mt-5 space-y-3">
          <h2 id={`stage-${stage}`} className="text-xl font-semibold tracking-tight">{label}</h2>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {cases.map((sample) => (
              <li key={sample.id}>
                <a href={`/demo/${sample.id}`} className="flex h-full flex-col gap-2 rounded-2xl border border-slate-200 bg-white p-4 hover:border-blue-500">
                  <span className="text-xs font-medium text-blue-800">{sample.category}</span>
                  <span className="flex items-start justify-between gap-2 font-semibold">
                    {sample.name} <ArrowRight className="mt-0.5 h-4 w-4 shrink-0 text-blue-800" aria-hidden="true" />
                  </span>
                  <span className="text-sm text-slate-600">{sample.location}</span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
