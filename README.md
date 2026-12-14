# ReserveFlow AI / 리저브플로우

**The all-in-one booking, AI customer-care and CRM platform for appointment-based businesses.**

ReserveFlow is a production-shaped, multi-tenant B2B SaaS for beauty salons, clinics, academies, studios and
fitness studios. Customers book online, an AI assistant answers questions 24/7 from the store's own knowledge
base, deposits are paid up front, and every lead moves through a kanban CRM until the customer comes back.

> Next.js 15 (App Router) · React 19 · TypeScript · Tailwind CSS v4 · Prisma · SQLite/PostgreSQL · Docker-ready

![Dashboard](public/screenshots/dashboard.png)

| Customer booking portal | CRM pipeline |
| --- | --- |
| ![Booking portal](public/screenshots/portal.png) | ![CRM](public/screenshots/crm.png) |

---

## Table of contents

- [Why ReserveFlow](#why-reserveflow)
- [Feature map](#feature-map)
- [Architecture](#architecture)
- [Data model](#data-model)
- [Quick start](#quick-start)
- [Demo accounts & URLs](#demo-accounts--urls)
- [How the booking engine works](#how-the-booking-engine-works)
- [AI customer care](#ai-customer-care)
- [Notifications & reminders](#notifications--reminders)
- [API surface](#api-surface)
- [Deployment](#deployment)
- [Verification](#verification)
- [Roadmap](#roadmap)

---

## Why ReserveFlow

Appointment businesses juggle four disconnected tools: a booking link, a messenger channel, a spreadsheet of
customers and a notebook of revenue. ReserveFlow connects them, so a single reservation updates the schedule, the
customer's 360° profile, the CRM stage, the payment record and the revenue report — at the same time.

Concrete outcomes the product is built around:

- **No-show reduction** — automatic D-1 and 2-hour-before Alimtalk/SMS reminders with per-store templates.
- **24/7 first response** — the assistant answers from FAQ, services, hours and policy, then hands off to a
  human with a ticket instead of losing the lead.
- **Deposit protection** — per-service deposits, mock card/e-wallet checkout, receipts and refunds on cancel.
- **Real multi-tenancy** — one account can own several stores with different business types, staff, services and
  branding; a store-level role model (owner / manager / staff) scopes what each person can change.

## Feature map

### 1. Multi-tenant B2B core
- Store (tenant) creation with industry presets (beauty, clinic, studio, academy, fitness) — services, hours,
  FAQ, deposit policy and booking questions are generated automatically.
- Store profile: branding colour, tagline, address/directions/parking, prep & aftercare notices, policies.
- Staff management with per-staff services, weekly shifts, colours and roles; invitations create real accounts.
- Tenant switcher for owners of multiple stores; every query is scoped by `tenantId`.

### 2. Public booking portal + embeddable widget (`/book/[slug]`)
- Responsive 5-step flow: service → staff → date & real-time slots → customer details (+ custom questions) →
  deposit payment → confirmation with receipt and add-to-calendar.
- Live availability computed from hours, breaks, holidays, staff shifts, service duration, buffers, lead time
  and the booking window.
- `/book/lookup` lets customers find a booking by phone (+ optional code), reschedule or cancel within policy,
  with automatic deposit refund.
- One-line iframe snippet (and popup-button variant) generated in **Settings → Widget**, with a live preview.
- `?embed=1` serves a compact widget layout for existing websites and blogs.

### 3. 24/7 AI customer care (`/api/chat` + floating widget)
- Grounded on the store's knowledge base: FAQ, services & prices, hours, parking/directions, prep/aftercare,
  cancellation policy, staff list.
- Intent detection (price, hours, location, booking, cancel, policy, prep, aftercare, staff, handoff) with
  Korean keyword matching; booking intent returns a deep link into the portal.
- After-hours mode appends a missed-hours notice and opens a support ticket when a human is requested.
- Optional LLM mode: set `OPENAI_API_KEY` and the same knowledge base becomes the system context for an
  OpenAI-compatible endpoint, with automatic fallback to the deterministic engine on error/timeout.
- Admin console: conversation transcripts, intent metadata, FAQ editor, booking-question editor and a
  simulator that shows exactly what the customer would see.

### 4. CRM lead pipeline
- Kanban across 신규 문의 → 예약 확정 → 방문 완료 → 노쇼/취소 → 재방문 케어, with drag-and-drop and optimistic
  updates.
- Owner/source/value filters and "my leads only".
- Lead drawer: stage change, owner assignment, expected value, next action date, notes and an activity timeline.
- Booking/cancel/no-show events update the pipeline and customer stats automatically.
- Customer 360: visits, lifetime spend, average ticket, no-show count, preferred services, tags, memo, booking
  history, notification history and payment receipts.

### 5. Smart timetable calendar
- Day view with one column per staff member (room/bed/chair equivalent), week view and month view.
- Click an empty slot to register a booking; drag a block to another staff/time to reschedule.
- Booking drawer: confirm, complete, no-show, cancel (with deposit refund), send Alimtalk, edit internal memo,
  change time.
- Conflict detection, closed-day/holiday overlays, staff filter and "today" jump.

### 6. Revenue & operations analytics
- Range switch (7/30/90 days): revenue, completed visits, average ticket, no-show rate, revisit rate, lead
  conversion, deposits collected.
- Daily revenue line chart, booking bars, channel donut, weekday bars, hour-of-day heatmap, top services and
  staff contribution, automatic insight sentences.
- CSV exports for bookings, customers and analytics.

### 7. Notifications & reminders
- Rule-based scheduler: confirm (instant), D-1 (24h), 2-hour reminder, revisit care; Alimtalk/SMS channels.
- Templates with `{{매장명}} {{고객명}} {{서비스}} {{담당자}} {{날짜}} {{시간}} {{예약번호}}` variables.
- Simulated gateway with masked recipients and delivery logs; idempotent `/api/cron/reminders` endpoint for
  cron/Vercel/Render schedulers.

### Design system
Off-white / slate / indigo palette in the spirit of Linear, Stripe and Toss — flat surfaces, 1px borders,
subtle shadows, tabular numerals, no gradient soup. Full dark mode (light / dark / system) with no flash on load.
Korean-first typography (Pretendard with system fallbacks) and `word-break: keep-all`.

---

## Architecture

```
Browser ──┬── /app/*         Server Components (RSC) + Server Actions
          ├── /book/[slug]   Public portal (client wizard + RSC shell)
          ├── /api/*         Route handlers (availability, chat, bookings, manage, cron, export)
          └── Embed widget   iframe → /book/[slug]?embed=1

Next.js 15 App Router
 ├── src/app/(app)/app/*      Authenticated console (dashboard, calendar, bookings, customers,
 │                            crm, assistant, messages, services, team, analytics, settings)
 ├── src/components/*         Design system, charts, calendar board, kanban, wizard, chat widget
 ├── src/lib/*                Auth/session, availability engine, booking service, payments,
 │                            chat engine (KB + LLM), notifications, analytics, time (KST)
 └── prisma/schema.prisma     22 models, tenant-scoped, SQLite by default → PostgreSQL switchable
```

**Runtime notes**

- All timestamps are stored as UTC instants; every business rule uses Asia/Seoul store-local dates
  (`src/lib/time.ts`), so "10:00 today" means the store's 10:00 regardless of server timezone.
- Availability is computed from a pre-fetched context (`loadAvailabilityContext`) so a month of slots costs a
  handful of queries instead of one query per day.
- Sessions are signed HttpOnly cookies (HMAC-SHA256) with scrypt password hashing — no external auth vendor.
- Every server action re-checks membership for the active tenant before writing.

## Data model

`User` · `Membership` · `Tenant` · `Staff` · `StaffService` · `StaffHour` · `BusinessHour` · `Holiday` ·
`ServiceCategory` · `Service` · `Customer` · `Booking` · `Payment` · `Lead` · `LeadActivity` ·
`Conversation` · `Message` · `SupportTicket` · `Faq` · `BookingQuestion` · `NotificationRule` ·
`NotificationLog`

The seed creates **3 stores, ~1,000 bookings across 75 past + 21 future days, 150 customers, 70 leads,
AI transcripts and reminder logs** so the product is demo-ready immediately.

---

## Quick start

Requirements: Node.js 20.9+ (npm 10+).

```bash
npm install            # installs deps and generates the Prisma client
cp .env.example .env   # defaults work out of the box (SQLite)
npm run setup          # prisma db push + demo seed
npm run dev            # http://localhost:3000
```

Production build:

```bash
npm run build
npm run start
```

Other scripts:

| Script | What it does |
| --- | --- |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run db:seed` | Re-seed demo data (wipes and rebuilds demo stores) |
| `npm run db:reset` | `prisma db push --force-reset` + seed |
| `npm run setup` | Generate client, push schema, seed |

## Demo accounts & URLs

| Role | Email | Password |
| --- | --- | --- |
| Owner (3 stores) | `demo@reserveflow.ai` | `demo1234` |
| Manager (Salon Muse only) | `manager@reserveflow.ai` | `demo1234` |

- Console: `/login` → `/app/dashboard`
- Salon Muse (beauty): `/book/salon-muse`
- Barun Dental (clinic): `/book/barun-dental`
- Grace Academy (education): `/book/grace-academy`
- Customer lookup / reschedule / cancel: `/book/lookup?tenant=salon-muse`
- Test card for the deposit simulator: `4242 4242 4242 4242`, `12/29`, `123`

---

## How the booking engine works

For a given store, service, staff member and date:

1. Business hours for the weekday (closed days and holidays short-circuit).
2. Intersect with the staff member's shift for that weekday.
3. Step through the slot grid (`slotIntervalMin`, default 15 min) until `close − duration`.
4. Reject slots that overlap the lunch break, an existing booking (plus per-service buffer), the lead-time
   window (default 2 hours) or the booking window (default 30 days).
5. Aggregate remaining times across staff so the portal can offer "first available" or a specific person.

Rescheduling re-runs the same checks for the target slot, resets reminder flags, and logs the change on the
lead timeline. Manual registrations from the calendar skip hours/lead-time checks (staff override) but still
prevent double-booking.

## AI customer care

```
message ─▶ intent scoring (Korean synonyms) ─▶ FAQ keyword match ─┐
                                                                ├─▶ grounded answer (KB engine)
store knowledge (FAQ, services, hours, policy, staff) ──────────┘
                                            │
                              OPENAI_API_KEY? ─▶ LLM with KB context ─▶ fallback on error
```

- Answers are **grounded**: if the knowledge base has no answer, the assistant offers a human handoff instead of
  inventing details.
- Booking intent returns `action = { type: "BOOKING", href: "/book/<slug>" }` so any surface (widget, simulator)
  can render a CTA.
- After hours: `isOpenAt()` checks hours, breaks and holidays; the reply includes the store's after-hours
  message and requests a ticket when a human is asked for.
- Every turn is stored (`Conversation`, `Message`) with intent, model and sources for auditing.

## Notifications & reminders

- `NotificationRule` rows define kind (`CONFIRM`, `D1`, `REMINDER`, `CARE`), channel, offset and template.
- `runReminderJob()` is idempotent: D-1 sends for bookings in the next 24h (not same-day), the 2-hour reminder
  uses its rule offset; flags `d1Sent`/`reminderSent` prevent duplicates.
- Call it from cron:

```bash
curl -H "Authorization: Bearer $CRON_SECRET" https://your-app.com/api/cron/reminders
```

- The included gateway is simulated (validates the recipient, masks it in logs and writes a
  `NotificationLog`). Swap `deliverMock()` in `src/lib/notifications.ts` for Solapi/NHN Toast to go live.

## API surface

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/availability?slug&serviceId&staffId&start&days` | Real-time slots (1–45 days) |
| POST | `/api/chat` | Assistant turn (stores conversation, creates tickets) |
| POST | `/api/public/bookings` | Create booking (+ deposit payment) |
| POST | `/api/public/lookup` | Find bookings by phone/code |
| POST | `/api/public/manage` | Customer reschedule / cancel |
| GET | `/api/public/ics/[code]` | Calendar invite (.ics) |
| GET | `/api/search?q=` | Console command palette search |
| GET | `/api/export/bookings?range=` · `/api/export/customers` · `/api/export/analytics?days=` | CSV exports |
| GET | `/api/cron/reminders` | Idempotent reminder job (secret-protected) |

Server Actions handle all authenticated mutations (bookings, CRM, services, staff, settings, FAQ, rules).

---

## Deployment

### Vercel
1. Import the repository, framework preset **Next.js**.
2. Set `DATABASE_URL` (Postgres recommended — see below), `AUTH_SECRET`, `NEXT_PUBLIC_APP_URL`,
   `CRON_SECRET`.
3. Add `npx prisma db push && npx tsx prisma/seed.ts` as a one-off build command (or run the seed once
   locally against the production database).
4. Add a Vercel Cron: `*/10 * * * *` → `/api/cron/reminders`.

### Render / Railway / Fly.io
- Build: `npm ci && npx prisma generate && npm run build`
- Start: `npx prisma db push --skip-generate && npx next start -p $PORT`
- Persist `DATABASE_URL` on a disk for SQLite, or point it at Postgres.

### Docker

```bash
docker compose up --build      # http://localhost:3000, demo data seeded on first boot
```

The entrypoint pushes the schema, seeds once per volume (`SEED_DEMO=false` to skip) and starts Next.js. The
SQLite file lives on the `reserveflow-data` volume at `/app/data/reserveflow.db`.

### Switching to PostgreSQL

1. `prisma/schema.prisma` → `datasource db { provider = "postgresql" }`
2. `DATABASE_URL="postgresql://user:pass@host:5432/reserveflow"`
3. `npx prisma db push && npm run db:seed`

No model changes are required (the schema avoids provider-specific enums).

---

## Verification

| Check | Command | Result |
| --- | --- | --- |
| TypeScript | `npm run typecheck` | 0 errors |
| Production build | `npm run build` | 28 routes, ~103 kB shared JS |
| E2E flow (Playwright) | `python3 e2e/verify.py --base http://localhost:3100` | log-in → 11 screens → booking → payment → lookup/cancel → tenant switch → mobile: 24 screenshots, **0 console errors** |
| Server actions | `python3 e2e/actions.py --base http://localhost:3100` | settings save, reminder job, CRM note, ⌘K search, booking status — pass, 0 errors |
| Store CRUD | `python3 e2e/crud.py --base http://localhost:3100` | manual booking, reschedule, service & FAQ create/delete — pass, 0 errors |

The E2E script (`e2e/verify.py`) logs in, walks every console screen, opens the public portal, talks to the AI
widget, completes a real booking with the payment simulator, finds it in `/book/lookup`, cancels it, switches
tenants and repeats the portal + dashboard on a 390×844 mobile viewport. Captured screenshots live in
`downloads/reserveflow_shots/` (outside the repo) and the product shots used above are in
`public/screenshots/`.

## Security notes

- Passwords hashed with scrypt (`scrypt$salt$hash`), sessions are signed HttpOnly/SameSite=Lax cookies (14 days).
- Every server action and API route re-resolves the session and the membership for the active tenant before reading or writing.
- Public endpoints only expose what a customer could see: `lookup` requires phone + store, `manage` requires the booking code and matching phone, and changes are blocked inside the 24-hour policy window.
- Deposit payments are a **simulated gateway** — no PAN is stored (only the last 4 digits and a receipt number) and no external charge happens.
- The embeddable portal is allowed via `Content-Security-Policy: frame-ancestors *` for `/book/*` only.
- Secrets live in env vars (`AUTH_SECRET`, `CRON_SECRET`, optional `OPENAI_API_KEY`); nothing sensitive is sent to the client bundle.

## Roadmap

- Real payment gateway (Toss Payments / Stripe) behind the existing `Payment` abstraction
- Alimtalk vendor integration + delivery webhooks
- Room/bed/chair resources per service (current model splits by staff)
- Recurring bookings for academies
- Franchise HQ dashboard across tenants
- Web Push + calendar sync (Google/Apple)

---

Built for Korean appointment-based businesses · UI copy in Korean, code and docs in English.
