import React from "react";

const STATUS_STYLES: Record<string, string> = {
  Reported: "bg-slate-100 text-slate-700 border-slate-200",
  "Under Investigation": "bg-blue-50 text-blue-700 border-blue-200",
  "Potential Match Found": "bg-indigo-50 text-indigo-700 border-indigo-200",
  "Awaiting Verification": "bg-amber-50 text-amber-800 border-amber-200",
  "Verification Passed": "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Awaiting Handover": "bg-cyan-50 text-cyan-800 border-cyan-200",
  Recovered: "bg-emerald-100 text-emerald-800 border-emerald-300",
  Closed: "bg-slate-200 text-slate-800 border-slate-300",
  Disputed: "bg-rose-50 text-rose-700 border-rose-200",
  "Strong potential match": "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Possible match": "bg-blue-50 text-blue-700 border-blue-200",
  "Weak match": "bg-amber-50 text-amber-700 border-amber-200",
};

export function StatusBadge({ label }: { label: string }) {
  const style = STATUS_STYLES[label] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${style}`}>
      {label}
    </span>
  );
}
