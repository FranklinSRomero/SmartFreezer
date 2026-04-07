# AGENTS.md

## Project
Telegram fridge assistant built with FastAPI.

## Goals
Build a robust MVP with:
- Telegram webhook integration
- text and audio ingestion
- Gemini-based structured extraction
- deterministic validation and draft completion
- inventory by lots
- reminders and meal recommendations
- Docker, tests, and README

## Rules
- Never invent missing business data.
- Keep business logic out of route handlers.
- Prefer small, composable services.
- Use PostgreSQL, SQLAlchemy 2 async, Alembic, Pydantic v2.
- Responses to end users can be in Spanish.
- Keep code production-oriented, not demo-oriented.
- Before finishing, run consistency checks on imports, routes, migrations, tests, and Docker setup.

## Definition of done
A local developer should be able to:
1. run docker compose up
2. apply migrations
3. start the API
4. hit healthcheck
5. process at least one text registration flow end-to-end
6. inspect at least one pending draft
7. run tests successfully