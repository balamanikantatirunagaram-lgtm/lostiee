# The Lost & Found Detective

A campus lost-and-found app that compares lost and found reports using photos, descriptions, location, time, and category. Six LangGraph stages intake reports, rank candidates, explain similarities, prepare ownership questions, send in-app alerts, and coordinate recovery. A campus administrator reviews ownership evidence before the owner and an independent administrator confirm handover.

## Try the public demo

[Explore 24 sample cases](https://lostiee.vercel.app/demo). Each case has a sample report, an investigation clue, and an outcome. The demo covers monitoring, ownership verification, campus review, scheduled handover, rejected matches, and recovery. These fictional cases are read-only and separate from live reports.

## Run the full writable demo locally

Install Node.js 22+, Python 3.11+ and uv. From the repository root:

```sh
npm ci
npm test
npm run typecheck
npm run build
npx playwright install chromium
npm run test:browser
```

Start the backend with `npm run backend:dev` and the frontend with `npm run dev` in separate terminals. Open `http://localhost:3000`. The default Next.js proxy routes API requests to port 8000. A fresh development database contains synthetic Northbridge reports, sample images, and demo accounts. The app runs locally without cloud credentials. Keep the demo on loopback.

- **Owner** · `alex.chen@northbridge.edu` / `Detective123!`
- **Finder** · `maya.patel@northbridge.edu` / `Detective123!`
- **Campus administrator** · `security.admin@northbridge.edu` / `Admin123!`
- **Super administrator** · `super.admin@northbridge.edu` / `Super123!`

### Suggested judge walkthrough

1. Sign in as the finder. Enter a found item, attach a photo, and provide a hidden identifier separately from the public description. Show the investigation trace after submission.
2. Sign in as the owner and inspect the seeded wallet in **AI Detective**. Open the weighted score breakdown and choose **Start Verification**. Answer with **Navy blue**, **Brass guitar pick**, and **Transit metro card**.
3. Sign in as the campus administrator. Open the wallet in the review queue, inspect the private evidence, and approve it. Open **Recovery** to schedule a desk and time.
4. Copy the release code from the owner's recovery view. Confirm receipt as the owner and confirm release as the administrator using that code. The case moves to **Recovered** and the investigation closes.

## Active services

| Capability | Implementation |
| --- | --- |
| Authentication | Local accounts with PBKDF2 password hashing, signed sessions in HttpOnly same-site cookies, and database-backed role and deactivation checks. |
| Persistence | Vercel connects to PostgreSQL for durable accounts, reports and recovery. Local development uses SQLite. Both keep report intake and investigation writes in one transaction. |
| Visual matching | A 512-dimensional descriptor encodes color, spatial and edge features. Hosted reverse search uses pgvector with an HNSW index. Optional Gemini labels visible objects and attributes. |
| Storage | Hosted image bytes are stored in PostgreSQL by default. Pending uploads and ID card images require authorization. Local development stores normalized JPEG files on disk. Cloudflare adapters are optional. |
| Notifications | In-app alerts with deduplication and read status. |
| Campus maps | Leaflet with OpenStreetMap tiles and a text alternative for plotted reports. |

The default matching weights are 40% image, 25% description, 15% location, 15% time, and 5% category. The default score thresholds are 85, 70, and 50. Automatic matching considers discoveries within 14 days of the loss on the same campus, with a 2 km radius where both reports have coordinates. Recovery always requires staff approval and two confirmations.

Use [.env.example](.env.example) to configure integrations. Large photos are resized in the browser and uploads are capped at 4 MB on Vercel. Gemini photo description requires explicit consent and skips photos declared as ID cards. Verification answers and report notes stay in the application database. [Gemini API reference](https://ai.google.dev/api/generate-content).

## Vercel deployment

The hosted app uses the Next.js and Python runtimes. Production requires a random server-only `SECRET_KEY` and a pooled `DATABASE_URL` for the restricted application role. The runtime role has access to the `lostiee` application schema. It has no schema-creation privileges. Deployment uses the Singapore function region to match the database.

Provision a PostgreSQL instance with pgvector in the `public` schema. Create the dedicated `lostiee_runtime` login and the isolated `lostiee` schema from a provisioning account. Apply [schema.sql](backend/app/db/schema.sql) and then [postgres.sql](backend/app/db/postgres.sql) with `search_path = lostiee, pg_catalog`. Seed the campus records before opening registration. Store the application's connection string in Vercel's production environment. The hosted environment blocks the documented local demo credentials.

The Dockerfile and Render blueprint remain available for single-instance operation with a persistent disk and HTTPS ingress. The SQLite deployment can create a campus with `python -m app.manage add-campus` and bootstrap a registered staff account with `python -m app.manage bootstrap-admin`.

## Design assumptions

- Reports in the same campus can match when the discovery happened on or after the reported loss. The match score is a lead for investigation. A campus administrator reviews evidence before the independent handover confirmations.
- Hosted browse pages show public report descriptions. Staff and owners receive access only to the private information allowed by their case role.
- The hosted demo uses a synthetic Northbridge campus. Campus identity verification, password reset email delivery, and push notifications remain pending. The shipped notification channel is in-app.

See [REQUIREMENTS.md](REQUIREMENTS.md) for requirement-by-requirement implementation and test links, [AUDIT.md](AUDIT.md) for engineering evidence, and [GitHub Actions](https://github.com/balamanikantatirunagaram-lgtm/lostiee/actions) for CI runs.
