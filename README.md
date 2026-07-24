# SmartFreezer

> **A Telegram assistant for your fridge and freezer:** record food by text or voice, see what you have, receive expiry reminders, and get meal ideas from your inventory.

[Leer en español](README.es.md)

SmartFreezer is a production-oriented FastAPI MVP for one focused job: making household food inventory reliable without turning it into manual data entry.

## Quick start

**You need:** Docker Compose, a Telegram bot token, and optionally a Gemini API key.

```bash
cp .env.example .env
# Set TELEGRAM_BOT_TOKEN and, for Gemini-powered features, GEMINI_API_KEY.
docker compose up --build
```

In another terminal, apply the database schema and verify the service:

```bash
docker compose exec api alembic upgrade head
curl http://localhost:8000/health
```

Expected result: `{"status":"ok"}`. Stop the stack with `docker compose down`.

> **Local fallback:** install development dependencies with `make install`, start PostgreSQL with `make db-up`, run `alembic upgrade head`, then `make run`.

## What you can do

| Need | Send the bot |
| --- | --- |
| Record food | `Save 2 kg of chicken that expires tomorrow` — text or audio |
| Check inventory | `/inventario` or a natural-language question |
| Track expiry | `/vence`, `/vence_hoy`, or `/vence_semana` |
| See reminders | `/recordatorios` |
| Finish a partial entry | Reply to the bot's follow-up question |
| Correct a draft | `No, it was 30 eggs and they expire in a month` |
| Get a meal idea | `/recomendar` |

The bot stores inventory as lots, supports an optional storage location, and creates a pending draft instead of inventing missing information.

## Telegram commands

| Command | Purpose |
| --- | --- |
| `/start`, `/help` | Onboarding, examples, and help |
| `/auth CODE` | Authorize a private chat when access control is configured |
| `/agregar` | Start a new food record |
| `/inventario` | Show active inventory |
| `/estado`, `/borradores` | Check the current transaction or pending draft |
| `/recordatorios` | Show upcoming reminders |
| `/vence`, `/vence_hoy`, `/vence_semana` | Show expiry information |
| `/recomendar` | Generate a meal suggestion from current lots |
| `/cancelar` | Cancel the active draft |

## How it is built

```text
Telegram webhook
  → FastAPI router
  → text or audio ingestion
  → Gemini interpretation + deterministic validation
  → PostgreSQL inventory, drafts, and reminders
  → APScheduler dispatches due reminders
```

| Layer | Responsibility |
| --- | --- |
| FastAPI | Telegram webhook, health check, and optional development routes |
| PostgreSQL + SQLAlchemy async | Inventory lots, conversation state, drafts, and reminders |
| Alembic | Database schema migrations |
| Gemini | Language interpretation, transcription, and meal-recommendation copy |
| APScheduler | Background reminder delivery |

The code is organized by responsibility: `app/api` for HTTP wiring, `app/services` for orchestration and integrations, `app/domain` for deterministic rules, `app/db` for persistence, and `app/jobs` for scheduled work.

## Configuration and access

Copy `.env.example` and set the values that match your deployment. The main variables are:

| Variable | Why it matters |
| --- | --- |
| `TELEGRAM_BOT_TOKEN` | Lets the service call the Telegram Bot API |
| `TELEGRAM_WEBHOOK_SECRET` | Verifies incoming webhook updates |
| `TELEGRAM_AUTH_CODE` | Optional plain access code for `/auth` |
| `TELEGRAM_ALLOWED_CHAT_IDS`, `TELEGRAM_ALLOWED_USER_IDS` | Optional allowlists that bypass `/auth` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini-powered interpretation and transcription |
| `TRANSCRIPTION_BACKEND` | Use `gemini` in normal operation; `stub` is for tests/local fallback |
| `ENABLE_DEV_ROUTES` | Enables unauthenticated inspection endpoints; keep it `false` outside local/admin use |

If `GEMINI_API_KEY` is empty, local development and tests use heuristic extraction and recommendation fallbacks. The primary Telegram endpoint is `POST /webhooks/telegram`; `/health` is always available.

## Design principles

- **The LLM interprets; the application decides.** Gemini can parse language, but validation, dates, state transitions, and persistence remain deterministic.
- **Ask instead of guessing.** Missing required data becomes a draft and one focused follow-up question.
- **One active transaction per user.** It keeps corrections, confirmations, and recovery predictable.
- **Audio follows the text path.** Once transcribed, voice and audio receive the same validation and draft behavior as text.
- **Optimize Telegram interaction.** Reply keyboards and progress signals reduce typing and make slower operations visible.

For the underlying design rationale and reusable patterns, see [docs/bot-design.md](docs/bot-design.md).

## Operations and checks

| Action | Command |
| --- | --- |
| Run linting | `make lint` |
| Run tests | `make test` |
| Start the Compose stack | `docker compose up --build` |
| Inspect health | `curl http://localhost:8000/health` |
| Stop the stack | `docker compose down` |

Compose connects the API to PostgreSQL at `db:5432`; a locally run API should instead use `localhost:5432`. The `:Z` bind-mount suffix in `docker-compose.yml` supports Podman SELinux and may be removed for plain Docker.
