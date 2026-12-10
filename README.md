# The Lost & Found Detective

A campus lost-and-found app that compares lost and found reports using photos, descriptions, location, time, and category. Six LangGraph stages intake reports, rank candidates, explain similarities, prepare ownership questions, send in-app alerts, and coordinate recovery. A campus administrator reviews ownership evidence before the owner and an independent administrator confirm handover.

## Run the demo

Install Node.js 22+, Python 3.11+ and uv. From the repository root:

```sh
npm ci
npm test
npm run typecheck
npm run build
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
| Persistence | FastAPI with SQLite, foreign keys, WAL mode and transactions for report intake and case transitions. |
| Visual matching | A normalized 512-dimensional Pillow/NumPy descriptor with color, spatial and edge features. Optional Gemini enriches object categories and visual attributes. |
| Storage | Local JPEG files by default. Optional Cloudflare R2 supports signed reads. Cloudflare Images is also available. |
| Notifications | In-app alerts with deduplication and read status. |
| Campus maps | Leaflet with OpenStreetMap tiles and a text alternative for plotted reports. |

The default matching weights are 40% image, 25% description, 15% location, 15% time, and 5% category. The default score thresholds are 85, 70, and 50. Recovery always requires staff approval and two confirmations.

Use [.env.example](.env.example) to configure integrations. The optional Gemini adapter sends normalized photos over HTTPS using the server-side API key. Keep sensitive identifiers out of uploaded photos. Verification answers and report notes stay in the application database. [Gemini API reference](https://ai.google.dev/api/generate-content).

## Single-instance deployment

The Dockerfile and Render blueprint run Next.js and FastAPI together. Use a persistent volume for `DATA_DIR`, HTTPS at the public ingress, `APP_ENV=production`, and a random `SECRET_KEY` of at least 32 characters. Demo accounts are blocked in production. The Vercel handler uses temporary SQLite storage and is unsuitable for a persistent instance in its current form.

On a fresh production instance, run these from the container's `/app/backend` directory:

```sh
.venv/bin/python -m app.manage add-campus MAIN "Main Campus" "Cambridge" 42.3736 -71.119
# Register the intended staff account through the application before bootstrapping it.
.venv/bin/python -m app.manage bootstrap-admin admin@example.edu
```

The PostgreSQL/pgvector migrations are included for future integration. The running app uses SQLite and local authentication. Email confirmation and password reset delivery, Firebase Cloud Messaging, Supabase Auth/Storage, CLIP/SigLIP, and YOLO remain unimplemented. See [AUDIT.md](AUDIT.md) for the requirement-by-requirement evaluation and verification results.
