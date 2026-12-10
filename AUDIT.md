# Lostiee submission and engineering evidence

Lostiee addresses the **Campus Life** vertical. It connects campus lost and found reports by combining image features, text, time, category, and location. A staff member reviews ownership evidence before the owner and an independent campus administrator can confirm a handover.

## Try the workflow

- [Live Vercel app](https://lostiee.vercel.app)
- [Read-only demo with 24 fictional cases](https://lostiee.vercel.app/demo) covering monitoring, ownership questions, staff review, scheduled handover, rejection, and recovery
- [Example recovered wallet](https://lostiee.vercel.app/demo/library-wallet)
- [GitHub Actions](https://github.com/balamanikantatirunagaram-lgtm/lostiee/actions)

The public sample cases are separate from the production database and require no account. For a writable demo with the seeded owner, finder, and campus staff, follow the local walkthrough in [README.md](README.md).

## Evidence by Hack2Skill criterion

| Criterion | Implemented evidence |
| --- | --- |
| Code quality | Thin domain routers, typed request validation, a shared SQLite/PostgreSQL schema, transaction-scoped graph processing, and centralized case notifications. The public landing and sample-case pages are server rendered with a separate layout from the signed-in workspace. |
| Security | HttpOnly signed sessions, server-side active-account and role checks, private ownership and pickup evidence, image type/dimension validation, metadata stripping, staff review, and independent handover confirmations. Cloud image description is opt-in and skips photos declared as ID cards. |
| Efficiency | Indexed campus and date lookups narrow automatic candidates before scoring. A 14-day default window and a 2 km default radius apply when both reports have coordinates. The matcher skips candidate image joins when the new report lacks a descriptor. Hosted reverse-image lookup uses an HNSW index. Large photos are resized in the browser before upload. |
| Testing | 24 backend scenarios and one Playwright journey cover validation, window/distance filtering, storage authorization, matching, cloud fallback, staff actions, recovery, and accessibility checks. CI runs the backend suite, builds Next.js, and runs the Chromium journey. |
| Accessibility | Keyboard skip links, form labels and help text, semantic navigation and timelines, status announcements, and a map text alternative. Playwright uses axe checks on the mobile workflow and desktop dashboard. |
| Problem statement alignment | Six cooperating LangGraph stages connect report intake to verified return. Explanations use match signals, owners receive in-app updates, and campus staff can review disputed claims, schedule pickup, and guard item release. |

## Scope and assumptions

- Matching operates within the report's campus. It uses only chronological, bounded candidates. Missing map coordinates retain text-based location comparison.
- Vercel hosts Next.js and FastAPI. The hosted API uses the existing PostgreSQL and pgvector database for durable accounts, reports, images, and handovers. Local development can use SQLite.
- Matching uses a local visual descriptor. Gemini can enrich photo descriptions when configured and consented to. In-app notifications are active. Identity-provider integration, email confirmation/reset delivery, and push delivery remain future work.
- Sample cases illustrate expected outcomes. Reported test counts come from the executable test suites.

## Reproducible checks

```sh
npm ci
npm test
npm run typecheck
npm run build
npx playwright install chromium
npm run test:browser
```

An isolated PostgreSQL benchmark with 3,000 synthetic 512-dimensional vectors queried five times per strategy recorded median execution times of **0.329 ms with HNSW** and **14.366 ms for an exact scan**. Both returned the same 10 IDs for that query. This measures database execution over synthetic vectors.
