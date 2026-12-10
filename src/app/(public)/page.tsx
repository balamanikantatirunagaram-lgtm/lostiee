import { ArrowRight, MapPin, PackageCheck, ShieldCheck } from "lucide-react";
import { DEMO_CASES } from "@/lib/demo-cases";

const workflow = [
  { title: "Report the item", text: "Add a photo, the campus location, and when it went missing or was found.", icon: MapPin },
  { title: "Review the match", text: "See which visual and context clues link two reports. Keep ownership answers private.", icon: ShieldCheck },
  { title: "Collect your item", text: "Campus staff review the evidence and arrange a pickup confirmed by both sides.", icon: PackageCheck },
];

export default function LandingPage() {
  return (
    <div className="space-y-12">
      <section className="grid gap-8 rounded-3xl bg-slate-950 px-6 py-9 text-white sm:px-10 sm:py-12 lg:grid-cols-[1.15fr_1fr] lg:items-center">
        <div className="max-w-xl space-y-5">
          <p className="text-sm font-semibold text-sky-300">Campus lost &amp; found</p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">Find what you left behind</h1>
          <p className="max-w-lg text-base leading-relaxed text-slate-300">
            Match campus reports using photos, location and time. Verify ownership with campus staff before arranging pickup.
          </p>
          <div className="flex flex-wrap gap-3">
            <a href="/demo" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-4 text-sm font-semibold text-slate-950 hover:bg-sky-100">
              Explore {DEMO_CASES.length} sample cases <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </a>
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
            <a href="/report-lost" className="inline-flex min-h-11 items-center text-sky-200 underline underline-offset-4">Report a lost item</a>
            <a href="/report-found" className="inline-flex min-h-11 items-center text-sky-200 underline underline-offset-4">Report a found item</a>
            <a href="/found-items" className="inline-flex min-h-11 items-center text-sky-200 underline underline-offset-4">Browse found items</a>
          </div>
        </div>

        <aside className="rounded-2xl border border-slate-700 bg-slate-900 p-5 sm:p-6" aria-labelledby="preview-title">
          <p className="mb-2 text-sm font-medium text-sky-300">Sample case</p>
          <h2 id="preview-title" className="text-xl font-semibold">A wallet left at the library</h2>
          <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-lg bg-slate-800 p-3">
              <dt className="text-slate-300">Last seen</dt>
              <dd className="mt-1 font-semibold">Library reading room</dd>
            </div>
            <div className="rounded-lg bg-slate-800 p-3">
              <dt className="text-slate-300">Found</dt>
              <dd className="mt-1 font-semibold">Library help desk</dd>
            </div>
          </dl>
          <a href="/demo/library-wallet" className="mt-3 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-sky-200 underline underline-offset-4">
            See how it was recovered <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </a>
        </aside>
      </section>

      <section aria-labelledby="workflow-title">
        <h2 id="workflow-title" className="mb-4 text-2xl font-semibold tracking-tight">From report to pickup</h2>
        <ol className="grid gap-4 md:grid-cols-3">
          {workflow.map(({ title, text, icon: Icon }) => (
            <li key={title} className="rounded-2xl border border-slate-200 bg-white p-5">
              <Icon className="mb-3 h-5 w-5 text-blue-800" aria-hidden="true" />
              <h3 className="font-semibold text-slate-900">{title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-slate-600">{text}</p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
