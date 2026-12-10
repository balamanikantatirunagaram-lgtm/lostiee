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
