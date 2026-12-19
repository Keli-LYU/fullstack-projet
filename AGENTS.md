# GearShare

## Stack and repository layout

The GearShare application lives at the repository root. All paths and commands below are relative to that directory.

- `backend/` exposes a FastAPI API using Pydantic, SQLAlchemy and PostgreSQL.
- `backend/app/routers/` defines HTTP routes and calls the service layer.
- `backend/app/services/` implements business rules and checks resource ownership.
- `backend/app/repositories/` handles data access and SQLAlchemy queries.
- `backend/app/models/` contains ORM models. `backend/app/schemas/` defines API contracts.
- `backend/alembic/versions/` contains Alembic migrations. `backend/tests/` contains pytest tests for the API.
- `frontend/` is a separate FastAPI application. Its Jinja2 templates are in `app/templates/` and its routes
  are in `app/routers/`. It calls the backend API through `app/api_client.py`.
- `docker-compose.yml` orchestrates PostgreSQL, the backend and the frontend.

## Common commands

Before the first launch, copy `.env.example` to `.env`, fill in the local settings and set a JWT secret unique to that environment.

```bash
docker compose up -d --build
docker compose run --rm backend pytest
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend alembic revision --autogenerate -m "description"
docker compose run --rm backend alembic upgrade head
```

The frontend runs at `localhost:8080` and the API documentation is at `localhost:8000/docs`.
The backend applies migrations automatically on startup. Review generated migrations and verify
`downgrade()` before applying them.

## Development conventions

- Use English for all GearShare pages, forms, buttons and user-facing feedback.
- Validate input formats with Pydantic models. Implement business rules in services and map business exceptions to HTTP responses at the API layer.
- Use `200` for successful reads and updates with a response body, `201` for creation and `204` for deletion without a response body.
  Use `401` for missing or invalid authentication, `403` when an authenticated user lacks permission,
  `404` for missing resources, `409` for business conflicts and `422` for invalid input.
- Write a test named `test_ac_<story>_<critère>_...` for each acceptance criterion, including expected rejections.

## Prohibited practices

- Never hardcode secrets or commit them to version control. Keep them in the local environment.
- Never edit an applied migration. Create a new migration for corrections.
- Never take the acting user's identity from the request body. Protected operations must use the current user obtained from a verified JWT.
