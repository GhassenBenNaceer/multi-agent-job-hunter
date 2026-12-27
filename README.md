# Multi-Agent Job Hunter

**AI-powered job discovery, eligibility assessment, compatibility ranking and automated Telegram notifications.**

![Python](https://img.shields.io/badge/Python-3.12-blue) ![n8n](https://img.shields.io/badge/Orchestration-n8n-orange) ![Streamlit](https://img.shields.io/badge/Frontend-Streamlit-red) ![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-blue) ![Status](https://img.shields.io/badge/Status-Functional%20MVP-green)

## Overview

Finding relevant jobs involves more than matching keywords in a CV. A vacancy can be professionally attractive while imposing mandatory location, work authorization or experience requirements that a candidate cannot satisfy.

Multi-Agent Job Hunter combines LLM-based profile extraction and job evaluation with deterministic eligibility checks, weighted scoring, quality review and scheduled delivery. The application uses real vacancies from the Himalayas API and keeps search history in PostgreSQL.

The backend and AI orchestration are implemented in n8n; Python and Streamlit provide the user interface. This repository documents a functional MVP tested with n8n Cloud and Supabase, not a permanently hosted public service.

## Key features

- Automatic extraction of structured candidate profiles from PDF CVs.
- Personalized search by role, region, seniority, employment type, work mode, salary and sponsorship preferences.
- Live job discovery through Himalayas.
- Separate eligibility decisions and compatibility scores, with criterion-level explanations.
- AI quality review followed by deterministic validation and ranking.
- Anonymous browser sessions with encrypted cookie persistence.
- Saved profiles, preferences, search results and execution history.
- Telegram linking using expiring connection tokens.
- Timezone-aware scheduled searches and notification deduplication.

## Application screenshots

### CV processing and preferences

![CV processing and preferences](docs/screenshots/01-cv-and-preferences.webp)

### Job matching

![Job matching](docs/screenshots/02-job-matching.webp)

A captured result has 76.9% compatibility but fails eligibility. High professional compatibility does not override mandatory requirements.

### Explainable eligibility assessment

![Eligibility explanation](docs/screenshots/03-eligibility-explanation.webp)

### Telegram connection

![Telegram connection](docs/screenshots/04-telegram-connection.webp)

### Automated search schedule

![Automation schedule](docs/screenshots/05-automation-schedule.webp)

### Telegram delivery

![Telegram notification](docs/screenshots/06-telegram-notification.webp)

This captured notification confirms delivery of a search summary: three jobs evaluated, one uncertain and zero new recommendations. It does not demonstrate a positive eligible recommendation.

## System architecture

```mermaid
flowchart TD
    U[Candidate] --> UI[Streamlit frontend]
    UI -->|HTTP API| API[n8n API workflows]
    API --> P[Candidate Profiler Agent]
    P --> DB[(Supabase PostgreSQL)]
    API --> DB
    API --> S[Job search pipeline]
    SCH[Scheduled trigger] --> D[Claim due schedules]
    DB --> D
    D --> S
    S --> H[Himalayas API]
    H --> N[Normalize and prefilter]
    N --> E[Job Evaluation Agent]
    E --> V[Validate structured evaluation]
    V --> Q[Quality Review Agent]
    Q --> R[Revalidate, score and rank]
    R --> DB
    R -->|Scheduled execution| T[Notification workflow]
    T --> TG[Telegram Bot API]
    T --> DB
    TG --> U
    U -->|Telegram Start| L[Account linking workflow]
    L --> DB
```

## Multi-agent design

| Agent | Responsibility | Output |
|---|---|---|
| Candidate Profiler | Extract professional experience, skills, education, languages and suggested roles from CV text | Structured candidate profile |
| Job Evaluation | Compare normalized vacancies against the profile and preferences | Eligibility criteria, compatibility dimensions and supporting evidence |
| Quality Review | Review evaluation consistency and flag or correct unsupported assessments | Quality review decision and corrections |

Agents are orchestrated through n8n workflows using structured outputs. Deterministic code validates the results and applies the final selection rules; the LLM does not independently decide which jobs are delivered.

## Matching methodology

### Eligibility gate

The evaluation considers geography, work mode, employment type, seniority, work authorization or sponsorship, minimum experience, mandatory languages and minimum salary.

- **PASS:** applicable mandatory criteria are satisfied according to available evidence.
- **FAIL:** at least one mandatory criterion fails.
- **UNKNOWN:** no mandatory failure is established, but required evidence is missing.
- **NOT_APPLICABLE:** an individual criterion does not apply.

Unknown eligibility is not treated as a verified match. These assessments are based on available listing and candidate information, not independent verification by employers.

### Compatibility score

| Dimension | Weight |
|---|---:|
| Technical skills | 30% |
| Professional experience | 20% |
| Responsibilities | 20% |
| Seniority | 10% |
| Education | 5% |
| Languages | 5% |
| Preferences | 10% |
| **Total** | **100%** |

The final score is a weighted combination of the evaluation dimensions. The MVP recommendation policy requires PASS eligibility, an accepted quality review and a minimum compatibility score of 50/100. The ranking logic caps recommendations at ten; the current search pipeline limits evaluation to three jobs per run.

Results are grouped into recommended, additional eligible, uncertain, ineligible and excluded jobs.

## Workflow inventory

All 13 workflow exports are in [`n8n/workflows/`](n8n/workflows/).

| ID | Workflow | Purpose |
|---|---|---|
| 01 | Candidate Profiler | Original standalone profile extraction workflow (retained for reference) |
| 02 | Job Search Pipeline | Discovery, normalization, evaluation, quality review, ranking and persistence |
| 03 | Telegram Bot | Token-based Telegram account linking and bot responses |
| 04 | Send Job Recommendations | Build and deliver search notifications; track previously notified jobs |
| 05 | Automated Job Search Scheduler | Claim due users, execute searches and calculate subsequent runs |
| 06 | API Create Session | Create anonymous user sessions |
| 07 | API Candidate Profile | Extract and persist candidate profiles |
| 08 | API Save Preferences | Validate and persist search preferences |
| 09 | API Get User Data | Retrieve profile, preferences, Telegram and schedule status |
| 10 | API Job Search | Trigger a manual search |
| 11 | API Search Results & History | Retrieve user-scoped results and execution history |
| 12 | API Telegram Connection | Generate expiring Telegram connection links |
| 13 | API Schedule Configuration | Validate and persist scheduling preferences |

Workflow 07 incorporates the profile extraction functionality used by the application; workflow 01 is not required as a public endpoint.

## API reference

Production webhook paths are relative to `N8N_BASE_URL`. Requests use `X-API-Key`; all endpoints except session creation also require `X-Session-Token`.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/webhook/api/session` | Create session |
| POST | `/webhook/api/profile` | Upload PDF (multipart field `CV`) |
| POST | `/webhook/api/preferences` | Save preferences |
| GET | `/webhook/api/user` | Retrieve account state |
| POST | `/webhook/api/search` | Run search |
| GET | `/webhook/api/results` | Results and history; optional `execution_id` |
| POST | `/webhook/api/telegram/connect` | Generate connection link |
| POST | `/webhook/api/schedule` | Save schedule |

## Database design

The schema is available in [`database/schema.sql`](database/schema.sql). It contains 11 application tables and no exported user records.

```mermaid
erDiagram
    USERS ||--o| CANDIDATE_PROFILES : has
    USERS ||--o| JOB_PREFERENCES : has
    USERS ||--o| TELEGRAM_CONNECTIONS : links
    USERS ||--o| SCHEDULES : configures
    USERS ||--o{ TELEGRAM_LINK_TOKENS : requests
    USERS ||--o{ SEARCH_EXECUTIONS : runs
    SEARCH_EXECUTIONS ||--o{ JOB_MATCHES : produces
    JOBS ||--o{ JOB_MATCHES : evaluated_in
    SEARCH_EXECUTIONS ||--o{ NOTIFICATIONS : generates
    NOTIFICATIONS ||--o{ NOTIFICATION_JOBS : contains
    JOBS ||--o{ NOTIFICATION_JOBS : delivered_as
```

Session and Telegram connection tokens are stored as hashes. Database constraints support user-scoped results, unique source job identifiers and notification deduplication. Row-level security is enabled on all application tables; backend access is mediated through n8n. Privileged database credentials must remain server-side.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | Python 3.12, Streamlit |
| HTTP client | HTTPX |
| Workflow orchestration and AI | n8n, OpenAI models, structured output parsing |
| Database | Supabase PostgreSQL |
| Job source | Himalayas API |
| Notifications | Telegram Bot API |
| Dependency management | uv |

## Repository structure

```text
multi-agent-job-hunter/
├── frontend/
│   ├── app.py
│   ├── api_client.py
│   ├── session_manager.py
│   ├── components.py
│   └── __init__.py
├── n8n/
│   └── workflows/          # 13 JSON exports
├── database/
│   └── schema.sql
├── docs/
│   └── screenshots/
├── .env.example
├── .gitignore
├── pyproject.toml
├── uv.lock
└── README.md
```

## Getting started

### Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/).
- An n8n instance with a reachable HTTPS webhook URL for Telegram.
- A dedicated Supabase project and PostgreSQL connection credentials.
- OpenAI API credentials with access to the configured models.
- A Telegram bot created through BotFather.

### 1. Install frontend dependencies

Clone this repository, enter its directory and run:

```bash
uv sync
cp .env.example .env
```

Configure `.env` locally:

```dotenv
N8N_BASE_URL=https://your-n8n-instance.example.com
N8N_API_KEY=your_api_key
COOKIE_SECRET=your_cookie_encryption_secret
```

Generate independent random values for the API key and cookie secret using `openssl rand -hex 32`. Keep the cookie secret stable across restarts. Never commit `.env`.

### 2. Restore the database

Use a fresh, dedicated Supabase project. Restore `database/schema.sql` using a compatible PostgreSQL client (`psql`) and the session pooler connection details. Review the SQL before running it; it is not a migration for an existing populated database.

Ensure `anon` and `authenticated` have no direct access to the application tables. The schema export omitted original privilege grants; verify access restrictions explicitly after restoration. Use server-side PostgreSQL credentials for n8n.

### 3. Configure n8n

1. Import the JSON exports from `n8n/workflows/`.
2. Recreate and assign PostgreSQL, OpenAI, Telegram and Header Auth credentials. The Header Auth credential must use `X-API-Key` with the same value as the frontend environment variable.
3. Re-select imported child workflows in Execute Workflow nodes, because workflow IDs can change on import. Check the search pipeline and scheduler references.
4. Update the bot username in the Telegram connection-link workflow to your own bot.
5. Verify model availability and webhook paths, then publish the API workflows and Telegram workflow. Ensure the same bot is not registered with a competing Telegram trigger elsewhere.
6. Enable the scheduler after verifying manual search and Telegram linking. Review its polling interval and execution costs.

Workflow exports are configuration templates; credentials must be configured independently. A fresh-instance restoration has not yet been validated end to end.

### 4. Run the frontend

```bash
uv run streamlit run frontend/app.py
```

Open the local Streamlit URL printed in the terminal. Upload a PDF CV, set preferences and run a search. In Automation, generate a Telegram link, press Start in Telegram, check the connection and save an enabled schedule.

## Security and privacy

The MVP uses anonymous bearer sessions, hashed tokens, encrypted browser cookies, server-side API credentials, expiring Telegram links and user-scoped database queries. Browser cookies are not a production-grade HttpOnly authentication system. Clearing cookies can lose access to an anonymous session.

CV content is processed by the configured LLM provider. Use synthetic or consented CVs when demonstrating the system. Public deployment would require stronger upload validation, rate limits, retention controls, least-privilege database credentials and a security review.

## Current limitations and future work

- Himalayas is the only job source; geographic prefiltering and source coverage can be improved.
- Evaluation is limited to three jobs per search in the MVP to control model usage.
- Strict eligibility can produce no recommendations when listing evidence is incomplete.
- LLM assessments can be incorrect; quality review is not a guarantee of accuracy.
- Anonymous sessions do not support cross-device recovery or conventional accounts.
- Scheduler availability depends on a continuously running n8n instance; failure recovery and concurrency handling need further hardening.
- Hosting and LLM usage may incur costs. A permanently available public deployment is not included.
- Fresh-instance restoration, production load testing and positive recommendation delivery are not independently verified in the documented screenshots.

Future work could expand job sources, improve geographic retrieval, introduce evaluation benchmarks and strengthen deployment reliability and security.
