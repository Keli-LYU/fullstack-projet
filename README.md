# GearShare

GearShare is a gear lending platform for students: list the gear you lend, find and reserve
available gear for a time slot, manage your account and leave a review after a loan.

This repository is the evaluated project for the *Fullstack data application* module (ESIEE, E5).
It is a **solo project** (one-person group).

## Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2.0, Alembic |
| Database | PostgreSQL 17 |
| Frontend | Separate FastAPI + Jinja2 application, talks to the backend only through the REST API |
| Auth | Users, hashed passwords, JWT |
| Tests | pytest (backend), unittest (frontend) |
| Containers | Docker Compose, 3 services (`db`, `backend`, `frontend`) |

## Quick start

```bash
git clone https://github.com/Keli-LYU/fullstack-projet.git
cd fullstack-projet
cp .env.example .env
# Replace JWT_SECRET in .env with a random value, for example:
#   python3 -c "import secrets; print(secrets.token_urlsafe(32))"
docker compose up -d --build
```

- Frontend: http://localhost:8080
- API docs: http://localhost:8000/docs

The backend applies the Alembic migrations automatically on startup.

## Account & Profile

Open [Account](http://localhost:8080/account) after signing in. Display names are unique
after trimming and Unicode case folding. A rename releases the old name without changing
ownership. Changing a password requires the current password and signs out every session.

**Upgrading an existing database** changes user IDs from integers to UUIDv7 strings and
invalidates old login tokens. Back up the database and pause writes before starting the
updated backend. Read the [migration and rollback notes](REVIEW-account-profile.md#rollout)
before upgrading. The [feature specification](docs/features/account-profile/fiche.md) and
[implementation plan](docs/features/account-profile/plan.md) track the acceptance tests.

## My Loans & My Listings

After signing in, open [My Loans](http://localhost:8080/my-loans) to switch between
**As Borrower** and **As Owner**. Filter by status, cancel an active reservation or
confirm a return as the owner. Borrowers can follow a completed loan to its review
form. The counts cover all loans in the selected role, across pages and filters.

[My Listings](http://localhost:8080/my-listings) shows all your items, including
unlisted ones. Edit an item, unlist it to stop new bookings or relist it. Unlisting
hides the item from the website catalog while keeping the detail link and existing
reservations usable. Only items with no reservation history can be permanently
deleted. Even a cancelled reservation protects an item from deletion.

The authenticated API adds `GET /reservations/history` (role, statut, skip, limit),
`GET /reservations/stats` (role) and `GET /items/mine` (skip, limit). Roles are
`borrower` (default) and `owner`. Status values are `active`, `terminee` and
`annulee`. Omit the status for all loans. No new migration is required.
Historical prices are unavailable, so the dashboard reports counts only.

See the [feature specification](docs/features/my-loans-listings/fiche.md),
[implementation plan](docs/features/my-loans-listings/plan.md) and
[verification notes](REVIEW-my-loans-listings.md).

## Tests

```bash
docker compose run --rm backend pytest
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend alembic check
```

## Repository layout

```text
.
├── backend/              FastAPI API: routers, services, repositories, models, schemas
│   ├── alembic/versions/ versioned migrations
│   └── tests/            pytest suite
├── frontend/             separate FastAPI + Jinja2 web app (calls the API through app/api_client.py)
├── docs/                 review notes, feature specs and implementation plans
└── docker-compose.yml
```

## How features are delivered

Each feature follows the same flow: feature spec (`docs/features/<name>/fiche.md`), validated
implementation plan (`docs/features/<name>/plan.md`), one commit per plan step on a
`feature/<name>` branch, review, pull request, merge. Every acceptance criterion has a test named
`test_ac_<story>_<criterion>_...`.

The agent setup (project instructions, `fiche-feature` skill, planner and reviewer agents) is
introduced with the first feature branch, `feature/avis`.

Because this is a solo project, each pull request is reviewed by a read-only reviewer agent
running in a fresh context, then re-read by me; the findings and decisions are recorded in the
pull request and in the review documents.

## Origin

The base application (séances 1 to 5) and the first feature (lender reviews, séance 6) were
built in my fork of the course repository,
[Keli-LYU/fullstack-data-application-2026](https://github.com/Keli-LYU/fullstack-data-application-2026),
under `seances/seance-4-webapp/tp/`. They were moved here so that the application sits at the
repository root. The commits of the `feature/avis` branch were replayed with their original
messages and author dates.
