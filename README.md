# The Lost & Found Detective

An autonomous, multi-agent AI Lost & Found investigation platform built for campus ecosystems using **Next.js 15 + TypeScript + Tailwind CSS**, **FastAPI**, **LangGraph**, **Gemini Vision**, **Cloudflare R2**, and **Supabase PostgreSQL + pgvector**.

---

## 1. Innovation & Problem-Solution Fit

Traditional campus lost-and-found portals are passive bulletin boards: they either leak sensitive item details (enabling fraudulent claims) or force students to manually scroll through hundreds of unindexed posts.

**The Lost & Found Detective** replaces passive CRUD lists with an **autonomous 6-agent investigation pipeline**:
- **Multimodal Visual + Contextual Matching:** Combines Gemini Vision (`gemini-2.5-flash`) object/brand/color extraction and 512-d normalized visual embeddings with Haversine GPS proximity, exponential temporal decay, and category compatibility.
- **Privacy-Preserving Ownership Verification:** Private item details (`private_identifying_details`, `expected_answer`) are never exposed publicly. The Verification Agent generates targeted questions and evaluates claimant responses semantically.
- **Human-in-the-Loop Governance:** AI similarity scores never declare legal ownership; Campus Administrators review disputed cases and co-confirm physical handovers with unique release codes (`NBU-XXXXXX`).

---

## 2. System Architecture

```mermaid
flowchart LR
  U["Student / Campus Admin Browser"] -->|"Next.js 15 (App Router + Leaflet)"| V["Vercel Edge / Next.js"]
  V -->|"/api/* & /health"| API["FastAPI ASGI (api/index.py)"]
  API -->|"6-Agent StateGraph"| LG["LangGraph Orchestrator"]
  LG -->|"Vision + Semantic Eval"| GEM["Gemini 2.5 Flash API"]
  API -->|"Signed Image URLs"| R2["Cloudflare R2 (S3 SigV4)"]
  API -->|"Persistence & Vectors"| DB["SQLite (local) / Supabase PostgreSQL + pgvector"]
```

---

## 3. Multi-Agent Investigation Workflow

```mermaid
flowchart TD
  A["1. Report Submitted (Lost or Found)"] --> B["Agent 1: ObjectDetectionAgent (Gemini Vision + 512-d Embedding + Duplicate Check)"]
  B --> C["Agent 2: IntelligentMatchingAgent (Weighted 0-100 Scoring)"]
  C --> D["Agent 3: ContextInvestigationAgent (Haversine Distance + Time Window)"]
  D -->|"Score >= 50"| E["Agent 4: OwnershipVerificationAgent (Private Q&A Generation)"]
  E --> F["Agent 5: NotificationAgent (Deduplicated Match & Admin Alerts)"]
  F --> G["Agent 6: RecoveryCoordinationAgent (Dual-Confirmed Handover)"]
```

### Weighted Matching Formula
$$\text{Match Score} = (0.40 \times \text{Image}) + (0.25 \times \text{Description}) + (0.15 \times \text{Location}) + (0.15 \times \text{Time}) + (0.05 \times \text{Category})$$

- **85–100:** Strong potential match
- **70–84:** Possible match
- **50–69:** Weak match
- **< 50:** Silent monitoring (no automatic notification)

---

## 4. Database Architecture (16 Normalized Tables)
Defined in `supabase/migrations/001_initial_schema.sql`, `002_rls_policies.sql`, and `003_seed_data.sql`:
- **Identity & Campus:** `users`, `profiles`, `campuses`, `campus_locations`
- **Reports & Vision:** `lost_reports`, `found_reports`, `item_images`, `image_embeddings` (`vector(512)` with HNSW cosine index)
- **Investigation & Verification:** `investigations`, `potential_matches`, `verification_questions`, `verification_responses`, `agent_logs`
- **Operations & Governance:** `notifications`, `recovery_records`, `audit_logs`

---

## 5. API Summary

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/auth/register`, `/api/auth/login`, `/api/auth/me` | `POST`, `GET`, `PATCH` | Registration, PBKDF2+HMAC auth, profile |
| `/api/images/upload` | `POST` | Upload to Cloudflare R2 + Gemini Vision + 512-d embedding |
| `/api/images/reverse-search` | `POST` | Visual reverse image search (rate-limited) |
| `/api/reports/lost`, `/api/reports/found`, `/api/reports/mine` | `GET`, `POST` | Submit & browse reports (private fields sanitized) |
| `/api/investigations` | `GET` | AI Detective dashboard KPIs, confidence distribution, agent logs |
| `/api/matches/{id}`, `/api/matches/{id}/action` | `GET`, `POST` | Match dossier & participant/admin actions |
| `/api/verification/{matchId}`, `/submit`, `/admin-review` | `GET`, `POST` | Private Q&A verification & admin dispute resolution |
| `/api/recovery`, `/schedule`, `/confirm` | `GET`, `POST` | Dual-confirmed physical handover (`owner` + `authority`) |
| `/api/admin/overview`, `/api/admin/users`, `/api/settings` | `GET`, `PATCH`, `PUT` | Campus spatial map, audit trail, RBAC, matching weights |

---

## 6. Local Development & Single-Project Vercel Deployment

### Local Development
```bash
# Terminal 1: Backend (FastAPI + LangGraph)
cd backend && uv sync && uv run uvicorn app.main:app --reload --port 8000

# Terminal 2: Frontend (Next.js at root)
npm install && npm run dev
```
Run tests:
```bash
npm test
```

### Single-Project Vercel Deployment
This repository is structured for **single-project Vercel deployment**:
- Next.js App Router lives at the root (`src/`, `package.json`, `next.config.ts`).
- FastAPI + LangGraph is exposed via `api/index.py` + `requirements.txt` and routed via `vercel.json`.
- Deploy with `npx vercel` or connect the Git repository in Vercel (Root Directory = `.`, Framework = `Next.js`) and set environment variables from `.env.example`.

---

## 7. Demo Accounts
- **Student (Owner):** `alex.chen@northbridge.edu` / `Detective123!`
- **Student (Finder):** `maya.patel@northbridge.edu` / `Detective123!`
- **Campus Administrator:** `security.admin@northbridge.edu` / `Admin123!`
- **Super Administrator:** `super.admin@northbridge.edu` / `Super123!`

---

## 8. Hack2Skill 3-Minute Demo Script & Presentation Outline

### Demo Script (2:30 – 3:00)
1. **0:00–0:30 (Problem & Landing):** Open `/` — explain why passive lost-and-found boards fail and introduce the 6-agent LangGraph architecture.
2. **0:30–1:15 (AI Intake & Reverse Search):** Sign in as `alex.chen@northbridge.edu` at `/login`, open `/report-lost`, upload an item photo (showing Gemini Vision + Cloudflare R2 signed storage + Leaflet pin), and submit to trigger all 6 agents live.
3. **1:15–1:55 (AI Detective & Verification):** Open `/investigations` and `/matches/match-wallet-1` to show the 91.4% weighted score breakdown and agent trace; click **Start Verification** (`/verification/match-wallet-1`) and answer the private questions (`Navy blue`, `Brass guitar pick`, `Transit metro card`).
4. **1:55–2:30 (Dual-Confirmed Recovery & Admin):** Show `/recovery` handover code (`NBU-...`), then sign in as `security.admin@northbridge.edu` to confirm authority release (`Recovered`) and inspect the Leaflet spatial map & audit trail on `/admin`.

### Presentation Deck Outline
1. Problem Statement & Campus Pain Points
2. Solution: Autonomous Digital Detective
3. Multi-Agent LangGraph Architecture
4. Weighted Multimodal Matching & Privacy-First Verification
5. Live Demo Walkthrough
6. Security, Scalability & Real-World Impact (Zero-leak verification, R2 signed URLs, multi-campus support)
7. Limitations & Future Scope (Direct Postgres connection pooling in serverless, FCM push workers, campus SSO/SAML)
# lostiee
