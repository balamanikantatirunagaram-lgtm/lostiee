# MASTER BUILD PROMPT — THE LOST & FOUND DETECTIVE

## Project Overview

Build a production-quality, AI-powered Lost & Found platform called **The Lost & Found Detective**.

**Domain:** Campus Life | Automation | Image Intelligence | Multi-Agent Collaboration

**Core concept:** An autonomous AI detective system that connects lost belongings with found-item submissions using computer vision, semantic search, contextual analysis, and coordinated AI agents.

This must not be a basic CRUD application. It should feel like an intelligent investigation platform where multiple AI agents collaborate to solve lost-item cases.

---

## 1. Technology Stack

Use the following architecture:

- Frontend: Next.js + React + TypeScript
- Styling: Tailwind CSS + shadcn/ui
- Backend: Python FastAPI
- Database: Supabase PostgreSQL
- Authentication: Supabase Auth
- Storage: Supabase Storage
- Vector Search: pgvector
- Image Intelligence: CLIP or SigLIP embeddings
- Object Detection: YOLO
- AI Agent Orchestration: LangGraph
- Notifications: Firebase Cloud Messaging
- Maps: Leaflet + OpenStreetMap
- Deployment: Vercel (frontend) + Render or Railway (backend)

Keep the architecture modular and API-driven.

---

## 2. AI Multi-Agent Architecture

Create six specialized AI agents.

### Agent 1: Object Detection Agent
- Analyse uploaded item images.
- Identify object categories.
- Extract visual characteristics.
- Detect colours, brands, shapes and distinguishing features.
- Generate image embeddings.
- Identify multiple objects in a single image.

### Agent 2: Intelligent Matching Agent
- Compare lost and found reports.
- Use vector similarity search.
- Compare object categories and descriptions.
- Identify visually similar items.
- Rank potential matches.
- Return confidence scores with explanations.

### Agent 3: Context Investigation Agent
Analyse:
- Time of loss and discovery.
- Location proximity.
- Campus buildings and zones.
- Object category.
- Report descriptions.
- Temporal relevance.

### Agent 4: Ownership Verification Agent
- Generate personalized ownership questions.
- Ask questions about hidden item characteristics.
- Verify details that are not publicly disclosed.
- Evaluate responses against the original report.
- Flag suspicious or inconsistent claims.
- Never expose private identifying information to other claimants.

### Agent 5: Notification Agent
- Notify users about potential matches.
- Provide match summaries.
- Send email and push notifications.
- Notify administrators about suspicious reports.
- Avoid duplicate notifications.

### Agent 6: Recovery Coordination Agent
- Coordinate the recovery process.
- Arrange secure handover through campus authorities.
- Track verification and handover status.
- Collect recovery confirmation.
- Close completed investigations.

### Agent Collaboration

Use LangGraph to coordinate agents.

Workflow:

1. User submits a report.
2. Detection Agent analyses the image.
3. Matching Agent searches the database.
4. Context Agent evaluates candidate matches.
5. System calculates a combined match score.
6. Verification Agent prepares ownership questions.
7. User receives a match notification.
8. Recovery Agent coordinates handover.
9. Case is marked resolved after confirmation.

Agents must use structured outputs, maintain investigation state, and log their actions.

Require human approval for sensitive ownership decisions and physical handovers.

---

## 3. Intelligent Matching Engine

Build a weighted matching algorithm.

Initial scoring configuration:

- Image similarity: 40%
- Description similarity: 25%
- Location proximity: 15%
- Time proximity: 15%
- Category compatibility: 5%

Formula:

Match Score =
(Image × 0.40) +
(Description × 0.25) +
(Location × 0.15) +
(Time × 0.15) +
(Category × 0.05)

Return a score between 0 and 100.

Matching thresholds:
- 85–100: Strong potential match
- 70–84: Possible match
- 50–69: Weak match
- Below 50: Do not notify automatically

These are initial thresholds and should be configurable.

Never treat a similarity score as proof of ownership.

---

## 4. Main Application Modules

### A. Authentication
- Student registration.
- Login and logout.
- Forgot password.
- Email verification.
- Student profile.
- Role-based access control.

Roles:
- Student
- Campus Administrator
- Super Administrator

### B. Lost Item Reporting

Form fields:
- Item name.
- Category.
- Item description.
- Last known location.
- Date and approximate time.
- Image uploads.
- Distinguishing characteristics.
- Contact preferences.

Categories:
- Electronics
- ID Cards
- Wallets
- Books
- Clothing
- Bags
- Accessories
- Keys
- Other

### C. Found Item Reporting

Form fields:
- Found item image.
- Detected object category.
- Description.
- Discovery location.
- Discovery date and time.
- Found condition.
- Current custody location.

Allow users to submit found items without revealing sensitive identifying details publicly.

### D. AI Detective Dashboard

Display:
- Total lost reports.
- Total found reports.
- Active investigations.
- Potential matches.
- Successfully recovered items.
- AI agent activity.
- Recent investigation events.
- Match confidence distribution.

### E. Match Investigation Interface

Each potential match should display:
- Lost item image.
- Found item image.
- Similarity score.
- Matching visual characteristics.
- Description similarities.
- Location and time comparison.
- AI-generated investigation summary.
- Verification status.

Provide actions:
- Start verification.
- Reject match.
- Flag for administrator review.
- View investigation history.

### F. Ownership Verification

Create a secure verification workflow.

Example:

A user reports losing a black wallet.

Instead of revealing every detail, the system asks:
- What distinctive item was inside the wallet?
- What colour was its interior?
- Can you describe a unique marking?

Store expected answers privately and compare them securely.

Allow administrators to review disputed cases.

### G. Recovery Management

Track statuses:

- Reported
- Under Investigation
- Potential Match Found
- Awaiting Verification
- Verification Passed
- Awaiting Handover
- Recovered
- Closed
- Disputed

---

## 5. UI/UX Design Direction

Create a premium, minimalist, professional AI investigation dashboard.

Design language:
- Modern SaaS interface.
- Clean typography.
- White/light grey surfaces.
- Deep navy or charcoal text.
- Subtle blue accent.
- Carefully designed status indicators.
- Rounded cards.
- Soft shadows.
- Smooth transitions.
- Responsive layouts.

Avoid:
- Generic AI gradients everywhere.
- Excessive animations.
- Cluttered dashboards.
- Oversized cards.
- Childish illustrations.

### Required Pages

1. Landing page
2. Login / Registration
3. Student dashboard
4. Report lost item
5. Report found item
6. Browse lost items
7. Browse found items
8. AI investigation dashboard
9. Potential match details
10. Ownership verification
11. My reports
12. Notifications
13. Recovery tracking
14. Administrator dashboard
15. User management
16. System settings

---

## 6. Database Architecture

Create normalized PostgreSQL tables:

- users
- profiles
- campuses
- campus_locations
- lost_reports
- found_reports
- item_images
- image_embeddings
- potential_matches
- verification_questions
- verification_responses
- investigations
- agent_logs
- notifications
- recovery_records
- audit_logs

Requirements:
- UUID primary keys.
- Foreign key constraints.
- Created and updated timestamps.
- Appropriate indexes.
- pgvector indexes.
- Row Level Security.
- Secure access to private verification information.

---

## 7. Advanced Features

Implement the following where feasible:

1. Visual reverse image search.
2. Duplicate report detection.
3. Natural language search.
4. Campus location heatmap.
5. Real-time match notifications.
6. AI-generated investigation summaries.
7. Multiple image comparisons.
8. Suspicious report detection.
9. Automatic investigation prioritization.
10. Multi-campus support.
11. Admin analytics.
12. Investigation audit trail.

---

## 8. Security and Privacy

- Never expose student phone numbers or email addresses publicly.
- Do not reveal all identifying item characteristics.
- Protect private verification answers.
- Enforce Supabase RLS.
- Validate uploaded file types and sizes.
- Use signed image URLs where appropriate.
- Rate-limit report creation and verification attempts.
- Log sensitive administrative actions.
- Require administrator approval for disputed or high-risk cases.
- Never allow AI agents to independently declare legal ownership.

---

## 9. Development Requirements

Build the project in phases.

**Phase 1:** UI, authentication, database and reporting workflows.

**Phase 2:** Image intelligence, object detection and embeddings.

**Phase 3:** Vector similarity and contextual matching.

**Phase 4:** Multi-agent orchestration with LangGraph.

**Phase 5:** Ownership verification and notifications.

**Phase 6:** Recovery coordination, analytics, security and deployment.

For every phase:
- Write clean, modular code.
- Create reusable components.
- Implement real backend integrations.
- Include error handling and loading states.
- Provide database migrations.
- Document environment variables.
- Include setup instructions.
- Test critical workflows.

Do not generate fake AI functionality disguised as working integrations.

If API keys are unavailable, implement clearly labelled mock adapters that can be replaced with real services.

---

## 10. Final Deliverable

Deliver a fully functional, responsive, AI-powered Lost & Found Detective platform.

The final application should demonstrate:

1. A student reporting a lost belonging.
2. Another student reporting a found belonging.
3. AI identifying visual similarities.
4. Multiple agents collaboratively investigating.
5. The system finding and ranking potential matches.
6. Secure ownership verification.
7. Notifications reaching the relevant users.
8. Successful recovery coordination.
9. An administrator monitoring investigations.

**Primary objective:** Make the platform feel like an autonomous digital detective that investigates lost belongings instead of merely storing reports.

Prioritize working end-to-end functionality, reliable AI matching, privacy, and an exceptional user experience over unnecessary features.

Start by creating the project structure, database schema, application shell, and complete UI. Then progressively integrate the backend and AI agents.