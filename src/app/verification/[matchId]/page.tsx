"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { AlertTriangle, CheckCircle2, Lock, ShieldCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function OwnershipVerificationPage() {
  const { matchId } = useParams<{ matchId: string }>();
  const router = useRouter();
  const { user, loading } = useAuth();
  const [data, setData] = useState<any>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    apiFetch(`/api/verification/${matchId}`)
      .then(setData)
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    if (user) load();
  }, [user, matchId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const payload = {
        answers: (data?.questions || []).map((q: any) => ({
          question_id: q.id,
          answer: answers[q.id] || "",
        })),
      };
      const res = await apiFetch(`/api/verification/${matchId}/submit`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setResult(res);
      load();
    } catch (err: any) {
      setError(err.message || "Verification submission failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleAdminDecision = async (decision: "approve" | "reject" | "dispute") => {
    setError("");
    setSubmitting(true);
    try {
      await apiFetch(`/api/verification/${matchId}/admin-review`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review could not be saved");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <p role="status">Loading verification…</p>;

  if (!user) {
    return (
      <Card className="p-8 max-w-lg mx-auto text-center space-y-4">
        <Lock className="w-8 h-8 text-blue-600 mx-auto" />
        <h1 className="text-lg font-semibold text-slate-900">Sign in to Verify Ownership</h1>
        <button
          onClick={() => router.push("/login")}
          className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium"
        >
          Sign In
        </button>
      </Card>
    );
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Ownership Verification</h1>
        <p className="text-sm text-slate-500">
          Campus staff review the claimant’s answers before approving a handover.
        </p>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          {error}
        </div>
      )}

      {result && (
        <Card
          className={`p-5 space-y-2 ${
            result.passed ? "border-emerald-200 bg-emerald-50/40" : "border-amber-200 bg-amber-50/40"
          }`}
        >
          <div role="status" className="flex items-center gap-2 font-semibold text-sm">
            {result.passed ? (
              <>
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                <span className="text-emerald-800">Submitted for Administrator Review ({result.evaluation_score}%)</span>
              </>
            ) : (
              <>
                <AlertTriangle className="w-5 h-5 text-amber-600" />
                <span className="text-amber-800">Flagged for Administrator Review ({result.evaluation_score}%)</span>
              </>
            )}
          </div>
          <p className="text-xs text-slate-700">{result.evaluator_notes}</p>
          {result.passed && (
            <button
              onClick={() => router.push("/recovery")}
              className="mt-2 px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-medium"
            >
              Proceed to Recovery Tracking
            </button>
          )}
        </Card>
      )}

      {data && !data.can_submit && !data.can_review && (
        <p role="status" className="text-sm text-slate-700">Case status · {data.match.status.replaceAll("_", " ")}</p>
      )}

      {data?.can_submit && <Card className="p-6 space-y-5">
        <form onSubmit={handleSubmit} className="space-y-4">
          {(data?.questions || []).map((q: any, idx: number) => (
            <div key={q.id} className="space-y-1.5">
              <label htmlFor={q.id} className="block text-sm font-medium text-slate-800">
                {idx + 1}. {q.question_text}
              </label>
              <input id={q.id}
                required
                maxLength={1000}
                value={answers[q.id] || ""}
                onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
                placeholder="Enter your private detail..."
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>
          ))}

          <button
            type="submit"
            disabled={submitting || !data?.questions?.length}
            className="w-full py-2.5 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {submitting ? "Evaluating Responses..." : "Submit Verification Answers"}
          </button>
        </form>
      </Card>}

      {(data?.responses || []).length > 0 && (
        <Card className="p-5 space-y-3">
          <div className="text-sm font-semibold text-slate-900">Verification Attempt History</div>
          <div className="space-y-2">
            {data.responses.map((r: any) => (
              <div key={r.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900">
                    Score: {r.evaluation_score}% • {r.passed ? "Passed" : "Flagged / Review"}
                  </span>
                  <span className="text-slate-400">{new Date(r.created_at).toLocaleString()}</span>
                </div>
                {r.admin_decision && <p>Staff decision · {r.admin_decision}</p>}
                {r.answers && <dl className="space-y-2">
                  {r.answers.map((answer: { question_id: string; answer: string }) => {
                    const question = data.questions.find((q: { id: string }) => q.id === answer.question_id);
                    return <div key={answer.question_id}>
                      <dt className="font-medium">{question?.question_text}</dt>
                      <dd>Claimant response · {answer.answer}</dd>
                      <dd>Finder evidence · {question?.expected_answer}</dd>
                    </div>;
                  })}
                </dl>}
              </div>
            ))}
          </div>
        </Card>
      )}

      {data?.can_review && (
        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <ShieldCheck className="w-4 h-4 text-blue-600" />
            Administrator Human-in-the-Loop Decision
          </div>
          <div className="flex gap-2">
            <button
              disabled={submitting}
              onClick={() => handleAdminDecision("approve")}
              className="px-3.5 py-2 rounded-lg bg-emerald-700 text-white text-xs font-medium"
            >
              Approve Ownership &amp; Handover
            </button>
            <button
              disabled={submitting}
              onClick={() => handleAdminDecision("dispute")}
              className="px-3.5 py-2 rounded-lg bg-amber-800 text-white text-xs font-medium"
            >
              Mark Disputed
            </button>
            <button
              disabled={submitting}
              onClick={() => handleAdminDecision("reject")}
              className="px-3.5 py-2 rounded-lg bg-rose-600 text-white text-xs font-medium"
            >
              Reject Claim
            </button>
          </div>
        </Card>
      )}
    </div>
  );
}
