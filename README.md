<p align="center"><img src=".github/banner.svg" width="100%" alt="Trek Saathi: a trail climbing a mountain to a flag"></p>

# Trek Saathi

![backend](https://img.shields.io/badge/backend-FastAPI%20%2B%20SQLAlchemy%202-009485)
![frontend](https://img.shields.io/badge/frontend-React%2018%20%2B%20TypeScript-3178C6)
![database](https://img.shields.io/badge/database-PostgreSQL-336791)
![licence](https://img.shields.io/badge/licence-permission%20required-A33)

**Find a trek in the Western Ghats, and book it with an organizer you can check.** A discovery and booking platform for trekking in India, starting with Karnataka.

### [Open the live site](https://trek-saathi.vercel.app)

> [!IMPORTANT]
> **You're welcome to read this code. To run, copy, change or share it, [ask me first](https://github.com/Shreyas3435/trek-saathi/issues/new?title=Permission%20request&body=Who%20I%20am%3A%0A%0AWhat%20I%20want%20to%20use%3A%0A%0AWhat%20for%3A%0A).** It is not open source.

## Three people, one trek

```mermaid
sequenceDiagram
    actor T as Trekker
    participant S as Trek Saathi
    actor O as Organizer
    actor A as Admin
    O->>S: Applies to list treks
    A->>S: Verifies the organizer
    O->>S: Publishes a trek with dates and seats
    T->>S: Asks for 2 seats
    S->>O: Booking request
    O->>S: Confirms
    S->>T: You're going
```

<details>
<summary><b>I'm a trekker</b></summary>

Search destinations and treks, see them on a map, look up who runs each one, save favourites, ask for seats and follow your bookings.
</details>

<details>
<summary><b>I'm an organizer</b></summary>

Set up your profile, publish treks, answer booking requests and read your reviews.
</details>

<details>
<summary><b>I'm the admin</b></summary>

Verify organizers, manage destinations and look after users.
</details>

## How it fits together

One React page talks to one FastAPI backend over a REST API, and the backend keeps everything in PostgreSQL. The map is loaded only when a visitor asks for it, so it stays out of the main bundle.

```mermaid
flowchart LR
    U([Visitor]) --> FE["Frontend<br/>React 18 · TypeScript · Vite · Tailwind"]
    FE -->|"REST · /api/v1"| BE["Backend<br/>FastAPI · SQLAlchemy 2"]
    BE --> DB[("PostgreSQL")]
    BE -. "Alembic migrations" .-> DB
    FE -. "Show map (OpenStreetMap tiles)" .-> OSM([Tile provider])
```

## What it doesn't do yet

Booking is a request that the organizer confirms by hand. There are no payments, no notifications and no live seat locking. These were left out of the first version on purpose.

## Run it, once you have permission

You need Python, Node.js and a Postgres database. FastAPI and SQLAlchemy 2 run the backend; React 18, TypeScript, Vite and Tailwind run the page.

<details>
<summary><b>1. Backend</b></summary>

```sh
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # set DATABASE_URL and SECRET_KEY
alembic upgrade head
python -m scripts.seed           # optional sample data
uvicorn app.main:app
```

API docs: <http://localhost:8000/docs>
</details>

<details>
<summary><b>2. Page</b></summary>

```sh
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open <http://localhost:5173>.
</details>

> [!CAUTION]
> The sample data creates accounts with a simple, known password (see `backend/scripts/seed.py`). Use it on your own machine only, never on a public site.

<details>
<summary><b>Where things live</b></summary>

```text
trek-saathi/
├─ backend/              FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL
│  ├─ app/
│  │  ├─ api/v1/         routes (auth, treks, bookings, organizers, reviews, …)
│  │  ├─ models/         SQLAlchemy models
│  │  ├─ schemas/        Pydantic request / response models
│  │  ├─ services/       booking & seat-availability logic
│  │  └─ core/           config, security, shared dependencies
│  ├─ alembic/           database migrations
│  └─ tests/             pytest
└─ frontend/             React 18 + TypeScript + Vite + Tailwind
   └─ src/
      ├─ pages/          one file per route
      ├─ components/     shared UI, layout and map
      ├─ queries/        TanStack Query hooks, one per resource
      └─ context/        JWT-backed auth state
```

Each package has its own README with the details: [backend/README.md](backend/README.md), [frontend/README.md](frontend/README.md).
</details>

## Deploying

The page is a static build and suits Vercel. The backend is a long-running process, so it needs a host such as Railway, Render or Fly.io, with managed Postgres from Neon, Supabase or the host. Details are in [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

## Want to use it?

Ask, and tell me what you have in mind.

- [Open a permission request](https://github.com/Shreyas3435/trek-saathi/issues/new?title=Permission%20request&body=Who%20I%20am%3A%0A%0AWhat%20I%20want%20to%20use%3A%0A%0AWhat%20for%3A%0A) (public, with the questions filled in)
- Email [shreyass3435@gmail.com](mailto:shreyass3435@gmail.com) if you'd rather keep it private

Please wait for a yes before you use anything. The full terms are in [LICENSE](LICENSE).
