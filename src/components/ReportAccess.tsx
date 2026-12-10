import Link from "next/link";
import { Card } from "@/components/ui/Card";

export function ReportAccess({ type, loading }: { type: "lost" | "found"; loading: boolean }) {
  if (loading) return <p role="status" className="text-sm text-slate-600">Loading your workspace…</p>;

  return (
    <Card className="mx-auto max-w-lg space-y-4 p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">Report a {type} item</h1>
      <p className="text-sm leading-relaxed text-slate-700">
        Sign in to submit and manage your report. Your verification answers and pickup details stay with your account.
      </p>
      <div className="flex flex-wrap items-center gap-4 text-sm">
        <Link href={`/login?next=/report-${type}`} className="inline-flex min-h-11 items-center rounded-lg bg-blue-800 px-4 font-semibold text-white hover:bg-blue-900">
          Sign in to continue
        </Link>
        <a href="/demo" className="inline-flex min-h-11 items-center font-medium text-blue-800 underline underline-offset-4">Explore sample cases</a>
      </div>
    </Card>
  );
}
