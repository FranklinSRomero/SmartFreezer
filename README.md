# SmartFreezer

Production-oriented MVP of a Telegram fridge assistant built with FastAPI, PostgreSQL, SQLAlchemy 2 async, Alembic, APScheduler, and Gemini.

## Purpose

SmartFreezer is a Telegram bot for day-to-day freezer and fridge tracking.
Its job is to let a user:

- register food by lot from text or audio
- recover gracefully when a message is incomplete
- answer natural-language questions about inventory, reminders, and upcoming expirations
- suggest meals from what is currently available

This repository is not a generic chatbot. It is a transactional assistant with deterministic persistence and validation around a narrow domain: household food inventory.

## What the MVP supports

- Telegram webhook ingestion for text, voice, and audio messages
- Telegram bot activity signal through maintained `sendChatAction("typing")`
- Structured extraction through Gemini with deterministic post-validation
- Pending drafts when required fields are missing
- Conversation state tracking for draft completion
- Natural correction flow for incomplete or mistaken draft turns
- Inventory stored by lots
- Optional storage location per lot
- Reminder scheduling with APScheduler
- Meal recommendation text generation
- Natural-language queries for inventory, upcoming reminders, upcoming expirations, pending drafts, and meal recommendations
- Spanish end-user responses

## How the Bot Works

At a high level:

1. Telegram sends an update to `POST /webhooks/telegram`.
2. The webhook service validates and deduplicates the update.
3. The router decides whether the update is a command, text, voice, audio, or unsupported.
4. Voice/audio is downloaded and transcribed, then routed through the same flow as text.
5. The text ingestion layer chooses between:
   - query/help behavior
   - full inventory registration
   - draft continuation
   - correction or confirmation of an existing draft
6. Deterministic normalization and validation decide whether to:
   - persist a lot immediately
   - create or update a pending draft
   - ask for one missing or doubtful slot
7. Reminder rows are created from the persisted lot, and APScheduler dispatches them later.

The key rule is: Gemini helps interpret language, but business state is decided locally.

### Conversational model

The bot is intentionally transactional:

- it tries to extract as many slots as possible in every turn
- it keeps one active draft per user
- it does not ask again for already captured fields
- it can apply natural corrections such as `eran huevos`, `no son 2, son 30`, or `no vence mañana, vence en un mes`
- if only one slot is doubtful, it confirms only that slot instead of reconfirming the whole registration
- text and audio converge into the same repair and validation flow

### Supported user intents

The bot currently supports:

- adding inventory
- continuing or correcting a pending registration
- checking current inventory
- checking pending drafts
- checking upcoming reminders
- checking upcoming expirations
- asking for meal recommendations
- help/onboarding

## Architecture

- `app/api`: HTTP routes and dependency wiring
- `app/services`: orchestration and integration boundaries
- `app/domain`: deterministic rules for quantities, dates, reminders, and recommendation ordering
- `app/db`: SQLAlchemy models, repositories, and session management
- `app/jobs`: APScheduler background jobs
- `app/templates`: user-facing Telegram response templates

Business logic stays in services and domain rules, not route handlers.

## Design Principles

These are the main design choices behind this bot:

- LLM for interpretation, not for truth.
  Gemini is used to interpret text/audio and generate recommendation copy, but dates, required fields, state transitions, and persistence are deterministic.
- Draft-first instead of silent guessing.
  If required business data is missing, the system creates a pending draft rather than inventing facts.
- One active transaction per user.
  The conversation state points to one draft in progress, which keeps the bot fast and predictable.
- Narrow domain, deep behavior.
  This is not trying to be a general assistant. It performs better because the domain is small and the business rules are explicit.
- Telegram UX should reduce typing.
  Reply keyboards are used for confirmation, correction, units, dates, and cancellation instead of forcing free-form replies for everything.
- Audio is not a separate feature.
  Audio is only another input modality; after transcription it should behave exactly like text.

## Lessons and Reusable Patterns

These design lessons are useful for similar LLM-assisted transactional bots:

- Do not let the model own the state machine.
  Let the model interpret turns, but keep draft state, retries, confirmation, and persistence in your own code.
- Distinguish `answer`, `correction`, `query`, `confirm`, and `cancel`.
  Most conversational awkwardness comes from treating every incoming message as the same kind of turn.
- Confirm only what is doubtful.
  Full-block confirmation is safe but slow. Slot-level confirmation is usually better UX.
- Fallbacks matter more than the happy path.
  A production bot needs graceful behavior when the model returns malformed JSON, low-value output, or 5xx responses.
- Audio should degrade cleanly.
  STT failure should become a user-facing recovery prompt, not just an exception in logs.
- Keep the reply channel visible.
  Long LLM turns need an activity signal; otherwise users think the bot is dead.
- Use drafts as a first-class concept.
  A draft table and a conversation state table are cheap, and they make recovery, debugging, and admin inspection much easier.

## Recent Design Decisions

Some recent production-facing decisions in this repo are worth calling out explicitly:

- Drafts stay `pending` until the user confirms and the lot is actually persisted.
  A draft being complete is not enough; otherwise a later `Sí` can be misread as a new message.
- Audio shows the transcript only when it helps.
  The bot now prepends `Te entendí: "..."` when an audio turn ends in a clarification or follow-up question, which helps distinguish STT errors from extraction errors without cluttering successful registrations.
- Expiry parsing is future-only and capped.
  Date resolution never accepts a past expiry and keeps the result within roughly one year. Day/month values without a year roll into the next valid year when needed.
- Container words are first-class.
  Phrases such as `paquete de papas` or `bolsa de palomitas` preserve the container in `item_name` and infer `unit='unidad'` without asking the user to restate the unit.
- Reminder queries use active lots as the source of truth.
  User-facing reminder text prefers the current lot name and renders reminder kinds as human text such as `vence pronto` instead of internal enum strings.
- Slow turns now expose progress.
  The Telegram router uses temporary progress messages for text and audio processing, and recommendation generation can stream partial text by editing a single Telegram message.

For a longer write-up of design decisions and reusable patterns, see [docs/bot-design.md](/var/home/steven/dev/frank/smartfreezer/docs/bot-design.md).

## Configuration

Copy the example environment and set your credentials:

```bash
cp .env.example .env
```

Important variables:

- `DATABASE_URL`
- `SYNC_DATABASE_URL`
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_WEBHOOK_SECRET`
- `TELEGRAM_AUTH_CODE`
- `TELEGRAM_AUTH_TOKEN_HASH`
- `TELEGRAM_ALLOWED_CHAT_IDS`
- `TELEGRAM_ALLOWED_USER_IDS`
- `GEMINI_API_KEY`
- `GEMINI_MODEL`
- `TRANSCRIPTION_BACKEND`
- `TRANSCRIPTION_STUB_TEXT`
- `ENABLE_DEV_ROUTES`

Notes:

- If `GEMINI_API_KEY` is empty, the app falls back to a local heuristic extractor and recommendation generator for local development and tests.
- `GEMINI_MODEL` must be a model name supported by the Google Generative Language API.
- `TRANSCRIPTION_BACKEND=gemini` uses Gemini multimodal audio understanding for transcription.
- `TRANSCRIPTION_BACKEND=stub` is only for tests or local fallback and requires `TRANSCRIPTION_STUB_TEXT`.
- If `TELEGRAM_AUTH_CODE` is set, private chats must authorize with `/auth TU_CODIGO` before they can use the bot.
- `TELEGRAM_AUTH_TOKEN_HASH` is still supported for backward compatibility, but `TELEGRAM_AUTH_CODE` is the recommended operator-facing setting.
- `TELEGRAM_ALLOWED_CHAT_IDS` and `TELEGRAM_ALLOWED_USER_IDS` are comma-separated allowlists that bypass `/auth`.

## Local Development

This repository is set up to work with Podman Compose and a containerized PostgreSQL instance.

Install:

```bash
make install
```

Start the stack:

```bash
podman compose up --build
```

Apply migrations from another shell:

```bash
podman compose exec api alembic upgrade head
```

Healthcheck:

```bash
curl http://localhost:8000/health
```

Stop the stack:

```bash
podman compose down
```

Fallback if you prefer running only PostgreSQL in a container and the API locally:

```bash
make podman-db-up
alembic upgrade head
make run
```

## Podman Notes

- In Compose, the API connects to PostgreSQL at `db:5432`.
- For the fallback local API workflow, point `DATABASE_URL` and `SYNC_DATABASE_URL` to `localhost:5432`.
- The bind mount in [docker-compose.yml](/var/home/steven/dev/frank/smartfreezer/docker-compose.yml) uses `:Z` for Podman SELinux compatibility.
- The Compose command intentionally runs without `--reload` so the app does not restart repeatedly inside the container.
- `ENABLE_DEV_ROUTES=true` exposes inspection endpoints such as `/drafts`, `/inventory/lots`, `/reminders`, and `/recommendations/preview`. Set it to `false` outside local/admin use.

## Telegram Commands and Access Control

The bot registers these Telegram commands automatically at startup:

- `/start`
- `/help`
- `/auth`
- `/agregar`
- `/inventario`
- `/estado`
- `/borradores`
- `/recordatorios`
- `/vence`
- `/vence_hoy`
- `/vence_semana`
- `/recomendar`
- `/cancelar`

To protect the bot from unauthorized use, set a plain secret in `TELEGRAM_AUTH_CODE`:

```env
TELEGRAM_AUTH_CODE=tu-codigo-secreto
```

After that, a user must run:

```text
/auth tu-codigo-secreto
```

before using the bot, unless their chat ID or Telegram user ID is in the allowlist.

If you already have a deployed SHA-256 hash, you can still use:

```env
TELEGRAM_AUTH_TOKEN_HASH=<sha256_hex>
```

## Telegram Webhook

Primary route:

```text
POST /webhooks/telegram
```

If `TELEGRAM_WEBHOOK_SECRET` is configured, Telegram must send the same value in `X-Telegram-Bot-Api-Secret-Token`.

## Useful API routes

- `GET /health`
- `POST /webhooks/telegram`
- `GET /drafts`
- `GET /drafts/{draft_id}`
- `GET /inventory/lots`
- `GET /inventory/lots/{lot_id}`
- `GET /reminders`
- `POST /recommendations/preview`

## End-to-end text flow example

Example webhook payload:

```json
{
  "update_id": 1001,
  "message": {
    "message_id": 1,
    "from": { "id": 777, "language_code": "es" },
    "chat": { "id": 777, "type": "private" },
    "text": "Guarda 2 kg de pollo que vencen mañana"
  }
}
```

If the message is complete, the app creates an inventory lot and schedules reminders.

If the message is incomplete, for example:

```text
Guarda 2 kg de pollo
```

the app creates a pending draft and asks for the missing field. You can inspect it with:

```bash
curl http://localhost:8000/drafts
```

Example complete user turn:

```text
Guarda 2 kg de pollo que vencen mañana
```

Example incomplete user turn that becomes a draft:

```text
Guarda pollo
```

Example natural correction while confirming:

```text
No, eran 30 huevos y vencen en un mes
```

Example natural query:

```text
¿Qué vence esta semana?
```

## Current Boundaries and Limits

- Gemini is used for extraction, draft-turn interpretation, transcription, and recommendation text.
- Gemini is not the source of truth for validation, dates, or persistence decisions.
- The bot currently uses Telegram reply keyboards, not inline callback buttons.
- There is one active draft transaction per user.
- `storage_location` is optional and nullable.
- Dev inspection endpoints remain unauthenticated if `ENABLE_DEV_ROUTES=true`.

## Tests and checks

Lint:

```bash
make lint
```

Tests:

```bash
make test
```

## Current implementation note

The repository uses an adapter-based transcription boundary. The primary path is Gemini multimodal transcription, and the `stub` backend remains available for tests and local fallback.
