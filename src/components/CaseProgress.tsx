import { Check } from "lucide-react";
import { Card } from "@/components/ui/Card";

const STEPS = ["Potential match", "Verify ownership", "Campus review", "Handover", "Recovered"];

const stages: Record<string, { index: number; label: string; description: string }> = {
  pending: { index: 0, label: "Potential match", description: "Compare both reports before starting ownership verification." },
  awaiting_verification: { index: 1, label: "Ownership questions ready", description: "The owner can answer the private questions." },
  awaiting_admin_review: { index: 2, label: "Waiting for campus staff", description: "Campus staff will review the evidence and post their decision." },
  flagged: { index: 2, label: "Campus review requested", description: "Campus staff will review this case and may request more evidence." },
  disputed: { index: 2, label: "More evidence needed", description: "Campus staff will review the claim before deciding whether to approve handover." },
  verification_passed: { index: 3, label: "Ownership approved", description: "Check Recovery for pickup details. Both the owner and campus staff must confirm the handover." },
  recovered: { index: 4, label: "Recovered", description: "The owner and campus staff confirmed the item was returned." },
  rejected: { index: -1, label: "Match closed", description: "This match is closed. Open reports can still receive other matches." },
  superseded: { index: -1, label: "Match closed", description: "One of these reports was resolved through another match." },
};

export function CaseProgress({ status }: { status: string }) {
  const stage = stages[status];
  if (!stage) return null;

  return (
    <Card className="space-y-4 p-4 sm:p-5">
      <div>
        <h2 className="text-base font-semibold text-slate-900">{stage.label}</h2>
        <p className="mt-1 text-sm text-slate-600">{stage.description}</p>
      </div>
      {stage.index >= 0 && (
        <ol aria-label="Case progress" className="grid gap-2 sm:grid-cols-5">
          {STEPS.map((step, index) => {
            const complete = index < stage.index || status === "recovered";
            const current = index === stage.index;
            return (
              <li key={step} aria-current={current ? "step" : undefined}
                className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 text-xs font-medium ${
                  current ? "border-blue-300 bg-blue-50 text-blue-800"
                    : "border-slate-200 text-slate-700"
                }`}
              >
                {complete ? <Check className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
                  : <span aria-hidden="true" className="min-w-4 text-center text-slate-600">{index + 1}</span>}
                {complete && <span className="sr-only">Completed: </span>}
                {step}
              </li>
            );
          })}
        </ol>
      )}
    </Card>
  );
}
