# Campus lost-and-found requirements

Source: [project brief](prompt.md), with the submission instructions supplied by the project owner. The owner's Vercel-only deployment also applies to the API. The table records working alternatives and marks incomplete requirements as **MISSING**. Test references identify evidence for behaviour. A build or file inspection only verifies structure.

The default report workflow runs the six LangGraph stages regardless of cloud settings. When users supply a photo, image processing produces a 512-dimensional visual descriptor locally and matching uses it automatically. Hosted reverse image search uses pgvector HNSW. The hosted Gemini adapter can describe an image with consent, and ID-card photos stay local. A similarity score never authorizes item release.

## Platform

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| Next.js frontend | [RootLayout](src/app/layout.tsx) | Production build, UI |
| React components | [CampusMap](src/components/CampusMap.tsx) and [CaseProgress](src/components/CaseProgress.tsx) | UI, Flow |
| TypeScript | [tsconfig.json](tsconfig.json) and [CI typecheck](.github/workflows/ci.yml) | CI |
| Tailwind styling | [globals.css](src/app/globals.css) | UI |
| shadcn/ui | **MISSING**. The project uses its own [Card](src/components/ui/Card.tsx) and [Badge](src/components/ui/Badge.tsx) components. A toolkit migration would replace working components. | UI covers the existing components |
| FastAPI backend | [FastAPI app](backend/app/main.py) and [router registration](backend/app/api/routes.py) | API, Flow |
| Supabase PostgreSQL | [get_conn and initialization](backend/app/db/database.py), [deployment setup](README.md#vercel-deployment) | Hosted smoke covers durable writes. CI uses SQLite |
| Supabase Auth | **MISSING**. The fielded system uses [register, login and logout](backend/app/api/auth.py) with application roles and session cookies. Switching identity providers requires account migration. | Auth verifies the active provider |
| Supabase Storage | **MISSING**. [upload_image and read_database_image](backend/app/api/images.py) use protected PostgreSQL image storage on Vercel. | Media and hosted smoke verify the active path |
| pgvector | [Vector schema and HNSW index](backend/app/db/postgres.sql), [reverse_image_search](backend/app/api/images.py) | Hosted smoke; API covers the SQLite fallback |
| CLIP or SigLIP embeddings | **MISSING**. [analyze_image_file](backend/app/services/vision.py) uses a fixed local 512-dimensional descriptor. Replacing it requires a model runtime and reindexing stored images. | Media verifies the active descriptor |
| YOLO object detection | **MISSING**. [analyze_image_file](backend/app/services/vision.py) uses local visual features and consent-gated Gemini object descriptions. | Media verifies the active implementation |
| LangGraph | [`_build_detective_graph`](backend/app/agents/detective_graph.py) | Flow checks the six-stage trace |
| Firebase Cloud Messaging | **MISSING**. [notification_node](backend/app/agents/detective_graph.py) and [case_notice](backend/app/services/notifications.py) deliver to the authenticated inbox. Push needs a configured service, registration and permission UI. | Inbox checks the working delivery path |
| Leaflet maps | [CampusMap](src/components/CampusMap.tsx) | UI, Flow |
| OpenStreetMap tiles | [CampusMap](src/components/CampusMap.tsx) | Browser tests stub remote tiles |
| Vercel frontend | [Next.js deployment](vercel.json) | Production build and hosted smoke |
| Render or Railway API | **MISSING in production**. The owner requires Vercel-only. [Vercel entry](api/index.py) serves FastAPI and a [Render blueprint](render.yaml) remains available. | Hosted smoke covers Vercel |
| Modular, API-driven architecture | [Domain routers](backend/app/api/routes.py), [apiFetch](src/lib/api.ts) | API, UI, Flow |

## Investigation agents

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| Analyze uploaded photos | [upload_image](backend/app/api/images.py), [analyze_image_file](backend/app/services/vision.py) | Media |
| Identify object categories | [analyze_image_file](backend/app/services/vision.py), [object_detection_node](backend/app/agents/detective_graph.py) | Provider and Media |
| Extract visual characteristics | [analyze_image_file](backend/app/services/vision.py) | Media |
| Detect colors | [`_nearest_color_name`](backend/app/services/vision.py) | Media |
| Detect brands | [`_call_gemini_vision`](backend/app/services/vision.py) provides brand where visible and consented | Provider |
| Detect shapes | [analyze_image_file](backend/app/services/vision.py) encodes visual edges and aspect ratio. **MISSING** dedicated shape labels. | Media |
| Detect distinguishing features | [`_call_gemini_vision`](backend/app/services/vision.py) supplies visible feature descriptions where consented | Provider |
| Generate image embeddings | [analyze_image_file](backend/app/services/vision.py) | Media, API |
| Identify multiple objects | [VisionResult](backend/app/services/vision.py) supports a list of detected objects in photo analysis | Provider |
| Compare lost and found reports | [intelligent_matching_node](backend/app/agents/detective_graph.py) | Triage, Match |
| Use vector search | [reverse_image_search](backend/app/api/images.py) uses HNSW when hosted. Automatic matching scores cosine similarity within its candidate scope. | Media, Hosted smoke |
| Compare categories | [category_similarity](backend/app/services/matching.py) | Match |
| Compare descriptions | [description_similarity](backend/app/services/matching.py) | Match |
| Find visually similar items | [reverse_image_search](backend/app/api/images.py) | Media, Hosted smoke |
| Rank candidates | [intelligent_matching_node](backend/app/agents/detective_graph.py) | Match, Triage |
| Report explained confidence | [compute_weighted_match](backend/app/services/matching.py) | Match |
| Investigate loss and discovery times | [intelligent_matching_node](backend/app/agents/detective_graph.py), [time_similarity](backend/app/services/matching.py) | Triage |
| Investigate location proximity | [location_similarity](backend/app/services/matching.py) | Triage, Match |
| Consider campus buildings and zones | [list_campuses](backend/app/api/campuses.py), [location_similarity](backend/app/services/matching.py) | Campus, Triage |
| Consider object category | [category_similarity](backend/app/services/matching.py) | Match |
| Consider report descriptions | [description_similarity](backend/app/services/matching.py) | Match |
| Assess temporal relevance | [intelligent_matching_node](backend/app/agents/detective_graph.py) | Triage |
| Generate personalized ownership questions | [ownership_verification_node](backend/app/agents/detective_graph.py) | Flow, Privacy |
| Ask about hidden characteristics | [ownership_verification_node](backend/app/agents/detective_graph.py) | Flow, Privacy |
| Verify details withheld from the public | [get_verification_workflow](backend/app/api/investigations.py) | Privacy |
| Evaluate responses against evidence | [evaluate_verification_answers](backend/app/agents/detective_graph.py) | Privacy, Review |
| Flag suspicious or inconsistent claims | [submit_verification_answers](backend/app/api/investigations.py), [object_detection_node](backend/app/agents/detective_graph.py) | Review, Suspicious |
| Hide private identifiers from other claimants | [`_assert_match_participant_or_admin` and sanitizers](backend/app/api/common.py) | Privacy |
| Notify the matching user | [notification_node](backend/app/agents/detective_graph.py) | Inbox |
| Provide match summaries | [context_investigation_node](backend/app/agents/detective_graph.py) and [get_match_details](backend/app/api/investigations.py) | Match, Flow |
| Deliver email notifications | **MISSING**. No configured email delivery provider. | Inbox covers in-app notifications |
| Deliver push notifications | **MISSING**. No configured FCM delivery provider. | Inbox covers in-app notifications |
| Alert admins about suspicious reports | [notification_node](backend/app/agents/detective_graph.py) | Suspicious |
| Suppress duplicate notifications | [notification_node](backend/app/agents/detective_graph.py) and [case_notice](backend/app/services/notifications.py) use unique dedupe keys | Inbox, Review |
| Coordinate recovery | [recovery_coordination_node](backend/app/agents/detective_graph.py) | Flow |
| Arrange secure campus-handover appointments | [schedule_handover](backend/app/api/recovery.py) | Flow, Review |
| Track verification and handover status | [get_verification_workflow](backend/app/api/investigations.py), [list_recovery_records](backend/app/api/recovery.py) | Flow, Review |
| Collect recovery confirmation | [confirm_handover](backend/app/api/recovery.py) | Flow, Review |
| Close completed investigations | [confirm_handover](backend/app/api/recovery.py) | Review |
| Run the agents after report submission | [create_lost_report and create_found_report](backend/app/api/reports.py), [run_detective_investigation](backend/app/agents/detective_graph.py) | Flow, Match |
| Structured outputs and investigation state | [InvestigationState and run_detective_investigation](backend/app/agents/detective_graph.py) | Flow, API |
| Log agent actions | [`_log_agent_action`](backend/app/agents/detective_graph.py) | API, Flow |
| Require human approval for ownership | [admin_review_verification](backend/app/api/investigations.py) | Privacy, Review |
| Require human confirmation for handover | [confirm_handover](backend/app/api/recovery.py) | Privacy, Flow, Review |

## Matching policy

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| Image similarity defaults to 40% | [compute_weighted_match and defaults](backend/app/services/matching.py) | Match |
| Description similarity defaults to 25% | [compute_weighted_match and defaults](backend/app/services/matching.py) | Match |
| Location proximity defaults to 15% | [compute_weighted_match and defaults](backend/app/services/matching.py) | Match |
| Time proximity defaults to 15% | [compute_weighted_match and defaults](backend/app/services/matching.py) | Match |
| Category compatibility defaults to 5% | [compute_weighted_match and defaults](backend/app/services/matching.py) | Match |
| Score range 0–100 | [compute_weighted_match](backend/app/services/matching.py) | Match |
| Strong at 85 and above | [classify_confidence](backend/app/services/matching.py) | Match |
| Possible at 70 to below 85 | [classify_confidence](backend/app/services/matching.py) | Match |
| Weak at 50 to below 70 | [classify_confidence](backend/app/services/matching.py) | Match |
| Suppress automatic match alerts below 50 | [context_investigation_node and notification_node](backend/app/agents/detective_graph.py) | Triage, Match |
| Configurable weights and thresholds | [update_system_settings](backend/app/api/admin.py) | Config |
| Scores are leads, staff determines release | [admin_review_verification](backend/app/api/investigations.py) and [confirm_handover](backend/app/api/recovery.py) | Review |

## Reporting, account and case actions

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| Student registration | [register](backend/app/api/auth.py) | Auth, Campus |
| Login and logout | [login and logout](backend/app/api/auth.py) | Auth, Flow |
| Forgot password | **MISSING** delivery. [forgot_password](backend/app/api/auth.py) returns a deliberate unavailable response until a provider is configured. | Auth tests unavailable and rate-limited responses |
| Email verification | **MISSING**. There is no token-delivery and verification flow. | — |
| Student profile | [get_me and update_me](backend/app/api/auth.py) | Auth |
| Student role | [register](backend/app/api/auth.py) | Auth |
| Campus administrator role | [require_admin](backend/app/core/security.py) and [`_scope_admin`](backend/app/api/common.py) | Privacy, Review |
| Super administrator role | [require_super_admin](backend/app/core/security.py) and [admin_update_user](backend/app/api/admin.py) | Config, Campus |
| Lost fields: name, category, description | [LostReportCreate](backend/app/models/schemas.py), [ReportLostPage](src/app/%28workspace%29/report-lost/page.tsx) | Flow, Triage |
| Lost fields: last location and date/time | [LostReportCreate](backend/app/models/schemas.py) | Flow, Triage |
| Lost fields: photo upload | [create_lost_report](backend/app/api/reports.py), [ReportLostPage](src/app/%28workspace%29/report-lost/page.tsx) | Media, Flow |
| Lost fields: distinguishing characteristics | [LostReportCreate](backend/app/models/schemas.py), [`_sanitize_lost`](backend/app/api/common.py) | Privacy |
| Lost fields: contact preferences | [LostReportCreate](backend/app/models/schemas.py) | Triage validates persistence and public redaction |
| Nine supported categories from Electronics through Other | [ItemCategory](backend/app/models/schemas.py) | Triage, UI |
| Found fields: photo and detected category | [FoundReportCreate](backend/app/models/schemas.py), [upload_image](backend/app/api/images.py) | Media, Match |
| Found fields: description and discovery location | [FoundReportCreate](backend/app/models/schemas.py) | Triage, Match |
| Found fields: discovery date and time | [FoundReportCreate](backend/app/models/schemas.py) | Triage |
| Found fields: condition | [FoundReportCreate](backend/app/models/schemas.py), [found form](src/app/%28workspace%29/report-found/page.tsx) | Triage validates persistence and public visibility |
| Found fields: custody location | [FoundReportCreate](backend/app/models/schemas.py), [`_sanitize_found`](backend/app/api/common.py) | Privacy, Review |
| Hide sensitive found details from public | [`_sanitize_found`](backend/app/api/common.py) | Privacy |
| Dashboard counts for lost reports, found reports, investigations, matches and recoveries | [get_investigations_dashboard](backend/app/api/investigations.py) | API, UI |
| Dashboard agent activity and recent events | [get_investigations_dashboard](backend/app/api/investigations.py), [investigation page](src/app/%28workspace%29/investigations/page.tsx) | Flow, UI |
| Dashboard confidence distribution | [investigation page](src/app/%28workspace%29/investigations/page.tsx) | UI |
| Show photos for both reports | [get_match_details](backend/app/api/investigations.py), [match page](src/app/%28workspace%29/matches/%5Bid%5D/page.tsx) | Media, UI |
| Show similarity score | [get_match_details](backend/app/api/investigations.py) | Match, UI |
| Show visual characteristics and description similarities | [compute_weighted_match](backend/app/services/matching.py), [match page](src/app/%28workspace%29/matches/%5Bid%5D/page.tsx) | Match, UI |
| Show location and time comparison | [compute_weighted_match](backend/app/services/matching.py), [match page](src/app/%28workspace%29/matches/%5Bid%5D/page.tsx) | Triage, UI |
| Show investigation summary | [context_investigation_node](backend/app/agents/detective_graph.py) | Match, Flow |
| Show verification status | [get_verification_workflow](backend/app/api/investigations.py) | Flow, Review |
| Start verification | [act_on_match](backend/app/api/investigations.py) | Flow, Review |
| Reject match | [act_on_match](backend/app/api/investigations.py) | Review |
| Flag a match for staff review | [act_on_match](backend/app/api/investigations.py) | Review |
| View investigation history | [get_match_details](backend/app/api/investigations.py) | API, UI |
| Store expected answers privately | [verification tables](backend/app/db/schema.sql), [get_verification_workflow](backend/app/api/investigations.py) | Privacy |
| Compare ownership answers securely | [evaluate_verification_answers](backend/app/agents/detective_graph.py) | Privacy, Review |
| Allow administrators to review disputes | [admin_review_verification](backend/app/api/investigations.py) | Review |
| Track Reported, Under Investigation, Potential Match Found and Awaiting Verification | [report intake](backend/app/api/reports.py), [context_investigation_node](backend/app/agents/detective_graph.py), [act_on_match](backend/app/api/investigations.py) | Match, Review |
| Track Verification Passed and Awaiting Handover | [admin_review_verification](backend/app/api/investigations.py), [schedule_handover](backend/app/api/recovery.py) | Flow, Review |
| Track Recovered and Closed | [confirm_handover](backend/app/api/recovery.py) | Flow, Review |
| Track Disputed | [submit_verification_answers](backend/app/api/investigations.py) | Review |

## Required pages and experience

| Route or requirement | Implementation | Evidence |
| --- | --- | --- |
| Landing `/` | [LandingPage](src/app/%28public%29/page.tsx) | UI |
| Login and registration `/login` | [auth page](src/app/%28workspace%29/login/page.tsx) | UI, Auth |
| Student dashboard `/dashboard` | [student dashboard](src/app/%28workspace%29/dashboard/page.tsx) | UI, Flow |
| Report lost `/report-lost` | [lost form](src/app/%28workspace%29/report-lost/page.tsx) | UI, Flow |
| Report found `/report-found` | [found form](src/app/%28workspace%29/report-found/page.tsx) | UI, Match |
| Browse lost `/lost-items` | [lost browse](src/app/%28workspace%29/lost-items/page.tsx) | UI, API |
| Browse found `/found-items` | [found browse](src/app/%28workspace%29/found-items/page.tsx) | UI, API |
| Investigation dashboard `/investigations` | [investigations page](src/app/%28workspace%29/investigations/page.tsx) | UI |
| Match details `/matches/:id` | [match page](src/app/%28workspace%29/matches/%5Bid%5D/page.tsx) | UI, Flow |
| Ownership verification `/verification/:id` | [verification page](src/app/%28workspace%29/verification/%5BmatchId%5D/page.tsx) | UI, Flow |
| My reports `/my-reports` | [reports page](src/app/%28workspace%29/my-reports/page.tsx) | UI, Auth |
| Notifications `/notifications` | [notifications page](src/app/%28workspace%29/notifications/page.tsx) | UI, Inbox |
| Recovery `/recovery` | [recovery page](src/app/%28workspace%29/recovery/page.tsx) | UI, Flow |
| Administrator dashboard `/admin` | [admin dashboard](src/app/%28workspace%29/admin/page.tsx) | UI, Flow |
| User management `/admin/users` | [users page](src/app/%28workspace%29/admin/users/page.tsx) | UI, Config |
| Settings `/settings` | [settings page](src/app/%28workspace%29/settings/page.tsx) | UI, Config |
| Clean typography, light surfaces, navy text and blue accents | [layouts](src/app/layout.tsx), [global styles](src/app/globals.css) and [landing](src/app/%28public%29/page.tsx) | UI checks contrast; visual style is a review judgement |
| Status indicators, rounded cards and subtle shadows | [Badge](src/components/ui/Badge.tsx), [Card](src/components/ui/Card.tsx), [CaseProgress](src/components/CaseProgress.tsx) | UI, Flow |
| Responsive layout and restrained motion | [global styles](src/app/globals.css), [navigation](src/components/Navbar.tsx) | UI, Flow |

## Data, security and advanced features

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| users, profiles, campuses, campus_locations | [DB schema](backend/app/db/schema.sql) | Auth, Campus |
| lost_reports, found_reports, item_images, image_embeddings | [DB schema](backend/app/db/schema.sql) | Match, Media |
| potential_matches, verification_questions, verification_responses | [DB schema](backend/app/db/schema.sql) | Privacy, Review |
| investigations, agent_logs, notifications, recovery_records, audit_logs | [DB schema](backend/app/db/schema.sql) | Flow, Inbox, Review |
| UUIDs for new operational records | [new_uuid](backend/app/db/database.py) and [schema](backend/app/db/schema.sql). Existing seed fixture IDs are stable text. | Auth, Match |
| Foreign keys | [DB schema](backend/app/db/schema.sql) | Media tests correct image association |
| Creation and update timestamps | [DB schema](backend/app/db/schema.sql), [now_iso](backend/app/db/database.py) | Review exercises scheduling and updates |
| Query indexes | [DB schema](backend/app/db/schema.sql), [Postgres schema](backend/app/db/postgres.sql) | Build and [query benchmark](AUDIT.md#reproducible-checks) |
| pgvector indexes | [Postgres HNSW schema](backend/app/db/postgres.sql) | Hosted smoke and query benchmark |
| Supabase RLS | **MISSING** on the active application schema. Vercel uses an isolated schema and restricted runtime role. The alternate [public-schema migration](supabase/migrations/004_backend_only_access.sql) enables RLS and revokes direct browser access in that legacy schema. | API authorization covered by Privacy |
| Keep verification evidence access scoped | [get_verification_workflow](backend/app/api/investigations.py) | Privacy, Review |
| Reverse-image search | [reverse_image_search](backend/app/api/images.py) | Media |
| Duplicate report detection | [object_detection_node](backend/app/agents/detective_graph.py) | Suspicious |
| Natural-language search | **MISSING** semantic browse. [`_browse_reports`](backend/app/api/reports.py) supports paginated literal text search. | API covers the supported text query |
| Campus location heatmap | [admin_overview](backend/app/api/admin.py), [CampusMap](src/components/CampusMap.tsx) | UI |
| Real-time match notifications | **MISSING** push or streaming. [notification_node](backend/app/agents/detective_graph.py) creates in-app alerts and [Navbar](src/components/Navbar.tsx) polls unread counts. | Inbox, Flow |
| AI investigation summaries | [context_investigation_node](backend/app/agents/detective_graph.py) creates evidence-based summaries. | Match, Flow |
| Multiple image comparisons | **MISSING** per-report galleries and comparisons. Available comparison uses one primary image per report. | Media validates the active path |
| Suspicious-report detection | [object_detection_node](backend/app/agents/detective_graph.py) | Suspicious |
| Automatic prioritization | [context_investigation_node](backend/app/agents/detective_graph.py) saves an investigation priority. | Match |
| Multiple campuses | [list_campuses](backend/app/api/campuses.py), [intelligent_matching_node](backend/app/agents/detective_graph.py) | Campus, Triage |
| Administrator analytics | [admin_overview](backend/app/api/admin.py) | UI, Config |
| Investigation audit trail | [`_log_agent_action`](backend/app/agents/detective_graph.py), [`_audit`](backend/app/api/common.py) | Flow, Review |
| Keep student emails and phones private | [`_sanitize_lost` and `_sanitize_found`](backend/app/api/common.py), [admin_list_users](backend/app/api/admin.py) | Privacy, Config |
| Hide privately identifying characteristics and verification answers | [sanitizers](backend/app/api/common.py), [get_verification_workflow](backend/app/api/investigations.py) | Privacy |
| Validate file type and size | [`_validate_image`](backend/app/api/images.py), [preparePhoto](src/lib/photo.ts) | Media, Flow |
| Use signed image URLs where appropriate | [presign_r2_get_url](backend/app/services/storage.py) signs optional R2 URLs. Hosted private images use [read_database_image](backend/app/api/images.py) and application authorization. | Media, Hosted smoke |
| Rate-limit report creation | [create_lost_report and create_found_report](backend/app/api/reports.py) | Triage verifies the affected write endpoint |
| Rate-limit verification attempts | [submit_verification_answers](backend/app/api/investigations.py) | Triage verifies the affected write endpoint |
| Log sensitive staff changes | [admin_update_user and update_system_settings](backend/app/api/admin.py), [admin_review_verification](backend/app/api/investigations.py) | Review, Config |
| Require staff approval for disputed or high-risk claims | [admin_review_verification](backend/app/api/investigations.py) | Review |
| Prevent autonomous ownership decisions | [confirm_handover](backend/app/api/recovery.py) and [admin_review_verification](backend/app/api/investigations.py) | Privacy, Flow |
| Reuse components and separate responsibilities | [components](src/components), [domain routers](backend/app/api/routes.py) | UI, production build |
| Error handling and loading states | [apiFetch](src/lib/api.ts), [verification](src/app/%28workspace%29/verification/%5BmatchId%5D/page.tsx) and [recovery](src/app/%28workspace%29/recovery/page.tsx) | Flow, UI |
| Database migrations | [local schema](backend/app/db/schema.sql), [active Postgres setup](backend/app/db/postgres.sql) | Hosted smoke, Campus |
| Document env vars and setup | [example env](.env.example), [setup guide](README.md) | Repository review and successful build |
| Test critical workflows | [CI workflow](.github/workflows/ci.yml) | API, Flow, UI |
| Real integrations with explicit fallback | [analyze_image_file](backend/app/services/vision.py), [get_system_settings](backend/app/api/admin.py) | Provider, Hosted smoke |
| Final demonstration: student submits lost and another submits found | [report creation](backend/app/api/reports.py) | Match, Flow |
| Final demonstration: visual matches and agent collaboration | [reverse_image_search](backend/app/api/images.py), [run_detective_investigation](backend/app/agents/detective_graph.py) | Media, Flow |
| Final demonstration: matches ranked, secure verification and notification | [matching and notifications](backend/app/agents/detective_graph.py), [verification](backend/app/api/investigations.py) | Match, Privacy, Inbox |
| Final demonstration: completed handover and staff monitoring | [confirm_handover](backend/app/api/recovery.py), [admin_overview](backend/app/api/admin.py) | Flow, Review |

## Verification references

| Reference | Reproducible check |
| --- | --- |
| API | [test_detective.py](backend/tests/test_detective.py), [test_public_contracts.py](backend/tests/test_public_contracts.py), [test_regressions.py](backend/tests/test_regressions.py) |
| Auth | [test_public_contracts.py](backend/tests/test_public_contracts.py), [session and role regression](backend/tests/test_regressions.py) |
| Campus | [test_operator.py](backend/tests/test_operator.py), [campus and inbox endpoint test](backend/tests/test_public_contracts.py) |
| Config | [system settings and staff authorization tests](backend/tests/test_public_contracts.py) |
| Flow | [mobile reporting and handover](tests/browser/recovery.spec.ts) |
| Inbox | [test_case_lifecycle.py](backend/tests/test_case_lifecycle.py), [test_public_contracts.py](backend/tests/test_public_contracts.py), [test_regressions.py](backend/tests/test_regressions.py) |
| Match | [weighted math and default flow](backend/tests/test_detective.py), [new reports regression](backend/tests/test_regressions.py) |
| Media | [upload and reverse search](backend/tests/test_detective.py), [image ownership](backend/tests/test_regressions.py), [upload cap](backend/tests/test_report_triage.py), [browser resizing](tests/browser/recovery.spec.ts) |
| Privacy | [authorization and recovery guards](backend/tests/test_detective.py), [private evidence regression](backend/tests/test_regressions.py) |
| Provider | [Gemini request contract](backend/tests/test_regressions.py), [consent, ID exclusion and outage fallback](backend/tests/test_report_triage.py) |
| Review | [test_case_lifecycle.py](backend/tests/test_case_lifecycle.py), [browser handover](tests/browser/recovery.spec.ts) |
| Suspicious | [duplicate report staff alert](backend/tests/test_report_triage.py) |
| Triage | [time and distance cases](backend/tests/test_report_triage.py) |
| UI | [automated axe and viewport checks for each page template](tests/browser/recovery.spec.ts) |
| Hosted smoke | [deployment evidence](AUDIT.md) |

## Public compatibility baseline

The routes above, `/demo`, and `/demo/:id` remain available. The backend method/path inventory is defined by [FastAPI startup](backend/app/main.py) and the [registered domain routers](backend/app/api/routes.py). A before-and-after comparison verified that the generated schema for all 34 HTTP operations is identical. The schema is available at `/openapi.json`; its media mount is `/uploads`. The browse routes now return 429 when their per-process threshold is reached. Existing success response shapes stay the same. The new `Retry-After` header also applies to existing rate limits.
