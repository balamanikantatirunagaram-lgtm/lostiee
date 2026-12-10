# Hack2Skill engineering audit

The scores use a 0–10 engineering rubric. They are estimates based on repository evidence. `prompt.md` is the complete project brief supplied in this checkout. No separately published official challenge statement or grading weights were identified.

## Baseline

| Parameter | Score | Evidence |
| --- | ---: | --- |
| Code quality | 5 | Typed request models and modular services, with an oversized API module, duplicated report code and an undefined variable in administrator review. |
| Security | 2 | Token roles remained valid after deactivation. Verification could unlock recovery without administrator review. Campus administrators could elevate roles. Report creation returned the opposing party’s private data. |
| Efficiency | 4 | Report listings, reverse search and matching issued per-row queries. External calls blocked async upload handlers, and the context agent called Gemini while holding a SQLite writer lock. |
| Testing | 3 | TypeScript passed. The Python suite passed 5 of 6 tests. The main journey failed on a live R2 DNS request because tests inherited workspace credentials. |
| Accessibility | 4 | Skip link, landmarks and some named controls existed. Several fields lacked associated labels. Browse upload was out of the keyboard tab order, and alerts were inconsistently announced. |
| Problem alignment | 5 | Six graph stages, reporting pages and in-app alerts exist. SQLite and local auth are the runtime. Several named cloud services and verification steps were incomplete. |
| Google services | 4 | Gemini used a real REST endpoint, but passed API keys in query strings. FCM status was inferred from configuration without a delivery implementation. |

## Prioritized findings and implementation order

| Severity | Location | Finding and fix |
| --- | --- | --- |
| Critical | `backend/app/api/routes.py`, `backend/app/core/security.py` | Guard private case responses, resolve user roles from the database on every authenticated request, limit role management to super administrators, and scope campus administrators. |
| Critical | `backend/app/api/routes.py`, `backend/app/agents/detective_graph.py` | Restrict ownership submissions to the owner, require human approval, enforce recovery state transitions, and keep private evidence out of external AI requests and shared responses. |
| High | `backend/app/core/config.py`, `backend/app/main.py`, `supabase/migrations` | Disable known demo credentials by default outside development and close direct database access paths around API policy. |
| High | `backend/app/api/routes.py`, `backend/app/services/storage.py`, `src/components/CampusMap.tsx` | Validate decoded images, strip metadata, bind uploads to owners, handle remote failures, and render map popup text with DOM text nodes. |
| High | `backend/tests` | Test against isolated SQLite and local storage. Exercise role boundaries, report privacy, verification and recovery. |
| Medium | `backend/app/api/routes.py`, `backend/app/agents/detective_graph.py`, `src/app` | Batch database reads, avoid unnecessary provider calls, add labels and live feedback, and verify keyboard and viewport behavior. |
| Medium | `README.md`, `Dockerfile`, `package.json` | Correct deployment and integration claims, add a frontend lockfile, and expose runnable validation commands. |

## Requirements coverage

| Brief section | Implemented and exercised | Remaining |
| --- | --- | --- |
| §1 Stack | Next.js, React, TypeScript, Tailwind, FastAPI, LangGraph, Leaflet, and optional Gemini and Cloudflare storage. | Supabase runtime, pgvector-backed search, Supabase Auth/Storage, CLIP/SigLIP, YOLO, native shadcn components, and hosted deployment verification. |
| §2 Six agents | Graph runs all six stages. Intake uses local descriptors and optional Gemini visual labels. Ranked candidates, contextual evidence, question preparation, deduplicated in-app alerts, and case closure are wired. | Outbound email and push alerts. Ownership questions use a generic prompt tied to hidden finder evidence. Campus staff handle cases that lack that evidence. |
| §3 Matching | The specified 40/25/15/15/5 weights and configurable thresholds. Reports match within a campus, with time, location and category checks, explanations, and similarity breakdowns. | Quality measurements on a labeled dataset and an indexed production vector query. |
| §4A Accounts | Local registration, login, logout, role management and profile read/update APIs. | Working email verification and reset delivery, full student profile UI, and campus identity-provider integration. |
| §4B–C Report intake | Lost and found report forms, validated and normalized images, typed location and optional map pins, date/time, private evidence, found condition and custody. | Multiple photos per report. Email and push delivery for contact preferences. |
| §4D–E Investigations | Dashboard counts, confidence, ranked matches, side-by-side photos, history, match actions and the scoped staff queue. | Summaries derive from measured scores. No separate generative summary service is active. |
| §4F–G Verification and recovery | Owner-only answers, staff review of evidence, dispute routing, scheduling, separate handover confirmations, and investigation closure. | Formal audit log tamper resistance and an operational process for collecting evidence outside the system. |
| §5 UI | All 16 requested routes exist. Typed search, keyboard-accessible image upload, native labels, visible focus and map alternatives support core flows. | Full manual screen-reader coverage and formal accessibility certification. |
| §6 Database | SQLite foreign keys, WAL, transactions, search indexes and audit records. PostgreSQL schema and pgvector migration are included, with direct browser-role grants revoked. | PostgreSQL-backed application, a production service role and production data migration. |
| §7 Advanced | Reverse image search, duplicate and suspicious report signals, token-based search, campus filtering, spatial admin markers, and audit history. | True semantic search, density heatmap, real-time browser delivery, multiple-image comparison and a complete campus management UI. |
| §8 Privacy | Private evidence scoped to the parties and staff, normalized images with limits, no ID photos in browse/search responses, owner-bound uploads, rate limits, and approval gates. | Server-side recognition of identifying text inside all public photos, cluster-wide rate limiting, and a formal security review before accepting real student data. |
| §9–10 Delivery | Local test commands, repeatable installation, environment template and a runnable judge walkthrough. | Hosted smoke test and credentials for the remaining production integrations. |

## Google service decision

| Service | Decision |
| --- | --- |
| Gemini API | Keep the optional object and attribute extraction. It runs over HTTPS with a server-side key header and validates structured output. One live call on a synthetic image returned one structured detection with the configured key. The 512-dimensional matching descriptor is computed locally. [Model reference](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) |
| Firebase / Firebase Auth / Firestore | Keep the current account and storage implementation for the demo. Reassess identity and persistence together before introducing another account or datastore. |
| Firebase Cloud Messaging | Relevant for the brief's push requirement. The shipped build uses in-app notifications. FCM still needs opt-in, device token registration, and a delivery worker. |
| Cloud Run / Cloud Storage | Cloud Run can host a future stateless deployment once the database is durable outside the instance. Current image storage already has local and Cloudflare adapters. |
| Maps Platform / Analytics | The current workflow uses Leaflet for campus mapping and internal case metrics. A second mapping provider or visitor tracking adds little to the judging demo. |

## Verification and risk

- Start the demo with synthetic accounts and reports. Production settings disable the known demo accounts. Existing real student data requires a separate deployment readiness review.
- Secret review covered environment ignore rules, committed file paths and recognizable credential formats in source. The workspace contains ignored environment files. The project has no evidence of those files in local Git history.
- Dependency advisory checks were successful after overriding the affected PostCSS version. Both npm and the Python lockfile scan reported zero known vulnerabilities. These scans establish the advisory status of the checked versions.
- Cloudflare network storage and hosted deployment were outside the verified demo path. The Docker engine was unavailable on this machine. A live Gemini request succeeded with a synthetic JPEG, and provider response validation and fallback are covered by an isolated test.

## Re-score

These scores estimate project readiness against the supplied brief. They carry equal weight and do not predict the organizer's score.

| Parameter | Before | After | Main evidence |
| --- | ---: | ---: | --- |
| Code quality | 5 | 7 | Shared browse components and query paths, typed input, normalized image intake, explicit workflow transitions, and consistent API errors. The main FastAPI router remains large. |
| Security | 2 | 7 | Current roles and active status checked per request, scoped case access, HttpOnly cookies, upload validation and ownership, private evidence isolation, and an independent handover approval gate. |
| Efficiency | 4 | 7 | Paginated lookups, batched images, indexed candidate joins, an unread-count endpoint, lazy images, and a local reverse lookup that avoids Gemini charges. Reverse matching still scans descriptors. |
| Testing | 3 | 8 | 12 passing Python tests, browser coverage of the full handover, dependency scans, TypeScript check and production build. Hosted workflows remain untested. |
| Accessibility | 4 | 7 | Zero violations in automated WCAG A/AA scans of the seven tested Chrome screens, plus keyboard checks and narrow/desktop viewport assertions. |
| Problem alignment | 5 | 7 | Verified lost/found → match → evidence → administrator approval → handover. The requirements matrix lists the remaining mandated technology and delivery items. |
| Google services | 4 | 7 | A live Gemini 3.5 Flash-Lite call returned validated structured output. Matching descriptors remain local and push delivery is pending. |
| **Total** | **27/70** | **50/70** | |

### Checks run

- `npm test` passed all 12 tests, including separate SQLite databases, input errors, upload ownership, rollback, case privacy, role revocation, admin approval, concurrent handover confirmations, and Gemini response validation and fallback.
- Chrome completed login, report submission, owner verification, administrator approval, both confirmations and sign-out. Keyboard checks covered the skip link and image-search control. Axe found no WCAG 2.0 A/AA or WCAG 2.1 AA violations across login, lost browse, lost reporting, verification, administrator overview, recovery, and the desktop dashboard at the tested viewports. This was an automated pass with keyboard spot checks.
- `npm run typecheck`, `npm run build`, `npm audit`, the Python dependency audit and `git diff --check` passed.
- A temporary PostgreSQL 16 database with pgvector routines loaded manually passed schema, HNSW index, table RLS, and browser-role grant assertions. This verified the checked-in policies with local Supabase role stand-ins. The managed Supabase installation and application adapter remain unverified.


## Second-attempt hardening

The official first attempt returned 90/100. Its lowest reported dimensions were efficiency at 80 and code quality at 84. The following changes address those areas along with the hosted registration blocker.

| Area | Evidence |
| --- | --- |
| Code quality | The API is split into domain routers. SQLite and PostgreSQL use one core schema, and Vercel's Python dependencies come from the backend lockfile. |
| Efficiency | Hosted matching uses an indexed campus/time range, keeps only the five highest-ranked candidates in memory, and uses pgvector for reverse image search. The application function is deployed in the database region. |
| Persistence | Registration, photo upload, matching, verification, and both recovery confirmations passed through the configured PostgreSQL role. The hosted database retains records across function instances. |
| Testing and accessibility | The repeatable Playwright suite verifies keyboard entry, mobile reporting, staff review, and dual handover. It includes axe scans across seven screens. The SQLite backend suite continues to cover authorization, rollback, input handling, and concurrent confirmations. |

A PostgreSQL benchmark queried the same 3,000 synthetic 512-dimensional vectors five times per strategy. Median database execution time was **0.329 ms with HNSW** and **14.366 ms for an exact scan**. The index returned the same ten IDs as the exact scan for the tested query. The benchmark measures database execution on synthetic data. Real-image retrieval quality and end-to-end request latency require separate measurements.

### Case flow follow-up

- Case updates, notifications, and audit records now commit together. Staff receive review alerts, owners receive decisions and pickup updates, and both parties receive a completion notice.
- Manual approval of a flagged or disputed claim requires staff to record the independent evidence they checked. Scheduling rejects past appointments. Repeated requests do not duplicate notifications or confirmation events.
- Match details show the current stage and the next action available to the signed-in user. The notification inbox links to review evidence or a specific handover.
- Added regression cases for rejection, missing verification questions, notification access, idempotent confirmation, competing matches, and transactional rollback. The browser journey now covers the staff review alert, scheduling, and the owner's handover link.
