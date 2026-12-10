import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ArrowLeft, CheckCircle2, Search, Signpost } from "lucide-react";
import { DEMO_CASES, DEMO_STAGES, findDemoCase } from "@/lib/demo-cases";

type Props = { params: Promise<{ id: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return DEMO_CASES.map(({ id }) => ({ id }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  return { title: `${findDemoCase(id)?.name ?? "Case"} | Lost & Found Detective demo` };
}

export default async function DemoCasePage({ params }: Props) {
  const { id } = await params;
  const sample = findDemoCase(id);
  if (!sample) notFound();

  const timeline = [
    { title: "Report intake", text: sample.lost, icon: Signpost },
    { title: "Find and compare candidates", text: sample.clue, icon: Search },
    { title: DEMO_STAGES[sample.stage], text: sample.outcome, icon: CheckCircle2 },
  ];

  return (
    <article className="mx-auto max-w-3xl space-y-7">
      <a href={`/demo#${sample.stage}`} className="inline-flex min-h-10 items-center gap-2 text-sm font-semibold text-blue-800 hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden="true" /> All sample cases
      </a>
      <header className="space-y-2">
        <p className="text-sm font-semibold text-blue-800">Read-only demo</p>
        <h1 className="text-3xl font-semibold tracking-tight">{sample.name}</h1>
        <p className="text-sm text-slate-700">{sample.category} · {sample.location}</p>
      </header>
      {sample.found && (
        <section className="grid gap-3 sm:grid-cols-2" aria-label="Compare sample reports">
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold">Lost report</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">{sample.lost}</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold">Found report</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">{sample.found}</p>
          </div>
        </section>
      )}
      <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6" aria-labelledby="timeline">
        <h2 id="timeline" className="text-xl font-semibold">Investigation timeline</h2>
        <ol className="space-y-4">
          {timeline.map(({ title, text, icon: Icon }) => (
            <li key={title} className="flex gap-3">
              <Icon className="mt-0.5 h-5 w-5 shrink-0 text-blue-800" aria-hidden="true" />
              <div>
                <h3 className="font-semibold">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-700">{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </article>
  );
}
