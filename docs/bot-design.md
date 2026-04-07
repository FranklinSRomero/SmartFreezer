# SmartFreezer Bot Design Notes

This document captures the main design decisions, tradeoffs, and practical lessons from building the SmartFreezer Telegram bot. It is meant to be useful both for maintainers of this repo and for engineers building other transactional assistants on top of Telegram, FastAPI, or similar stacks.

## What This Bot Is

SmartFreezer is not a general-purpose chatbot.

It is a narrow, transactional assistant that helps a user:

- register food inventory by lot
- continue incomplete registrations through drafts
- query inventory, reminders, and expirations
- ask for meal suggestions

The main product goal is not open-ended conversation. The goal is low-friction completion of real inventory tasks.

## Why the Architecture Looks Like This

### 1. LLM-assisted, not LLM-owned

Gemini is used for:

- text extraction
- draft-turn interpretation
- audio transcription
- recommendation wording

Gemini is not used for:

- deciding whether business data exists
- inventing quantities, units, or dates
- deciding whether a lot should be persisted
- managing conversation state
- computing reminder timestamps

This split is deliberate. It keeps the system easier to debug, test, and trust.

### 2. Drafts are first-class state

The bot stores incomplete work in `drafts` and links a user to one active draft through `conversation_states`.

That gives several benefits:

- the bot can ask for only what is missing
- the user can leave and come back later
- corrections can patch existing data instead of restarting from zero
- support/admin routes can inspect real pending work

This is more reliable than trying to keep all conversational state in prompt history alone.

### 3. One active transaction per user

This MVP uses one active draft per user. That constraint is worth keeping unless product requirements force parallel transactions.

Why:

- reasoning gets simpler
- corrections are less ambiguous
- Telegram UX stays clear
- debugging is easier

For household inventory, this tradeoff is usually good.

## Conversational Design Decisions

### Extract all slots every turn

A common mistake in chat form flows is to ask for a single field and then only parse that field.

This bot tries to extract all useful slots from every turn:

- `item_name`
- `quantity`
- `unit`
- `expires_on`
- `storage_location`
- `notes`

That makes turns like `eran 30 huevos y vencen en un mes` work naturally.

### Distinguish turn types

Most conversational awkwardness comes from treating every incoming message as the same kind of thing.

The bot improves when it can distinguish between:

- answer
- correction
- query
- confirm
- cancel
- restart
- unknown

Once you classify the turn, the rest of the flow becomes much easier to reason about.

### Confirm only what is doubtful

Full-block confirmations are safe but slow:

> Voy a guardar 30 unidad de huevos, vence el 2026-05-06. ¿Confirmo?

That is often the wrong UX when only one slot was inferred.

A better rule is:

- if everything required is explicit, persist directly
- if one slot was inferred or weak, confirm only that slot
- if several slots are doubtful, ask for the next missing or ambiguous one

This gives a more transactional feel without silently guessing too much.

### Use buttons for closed choices

Telegram reply keyboards are simple but high leverage. They reduce typing and reduce misparsing.

In this bot they are used for:

- confirmation
- correction
- cancel
- unit choices
- quick date choices

For this MVP, reply keyboards were preferred over inline callbacks because they are cheaper to add and fit the existing router and webhook flow.

## Audio Design Notes

Audio should not become a separate conversational system.

The right shape is:

1. receive audio
2. transcribe it
3. feed transcript into the same repair and validation flow as text

That means the real quality bar for audio is not just STT accuracy. It is whether the post-transcription flow can recover well from imperfect transcripts.

Also important:

- STT failures must degrade into user-visible recovery prompts
- long processing should keep Telegram activity visible
- audio should never bypass draft logic or deterministic validation

### Show the transcript only when it adds value

For audio turns, the raw transcript is useful mainly when the system is unsure.

The current rule is:

- do not echo the transcript on clean, direct registrations
- do echo the transcript when the bot asks a follow-up question or says it did not understand enough

Why:

- users get immediate visibility into what the STT layer actually heard
- this makes it much easier to debug whether a failure came from transcription or slot extraction
- it avoids cluttering the happy path with repeated transcript text

### Progress feedback matters more for audio than text

Audio turns have multiple latency steps:

1. download the media from Telegram
2. transcribe the audio
3. interpret the resulting text
4. validate and persist or ask for clarification

`sendChatAction("typing")` helps, but it is often not enough because users still do not know whether the delay is network, STT, or reasoning.

The bot now uses a temporary progress message for longer turns. For audio it can move through states like:

- `Procesando audio...`
- `Descargando audio...`
- `Transcribiendo audio...`
- `Entendiendo lo que dijiste...`

That message is deleted after the final reply is ready, so it improves observability without polluting the chat history.

### Audio prompts should preserve temporal language

One practical failure mode was that the STT layer sometimes dropped or distorted date phrases such as `mañana` or `20 de abril`.

The prompt for audio transcription now explicitly tells Gemini to preserve:

- quantities
- units
- product names
- temporal expressions such as `mañana`, `pasado mañana`, and calendar dates

This does not fully eliminate STT mistakes, but it reduces the chance that the temporal phrase is lost before deterministic date resolution gets a chance to run.

## Date Resolution Rules

Expiry handling needed stricter rules than generic date parsing.

The current design is:

- expiry dates must never resolve into the past
- expiry dates must stay within a one-year horizon from the reference date
- when a user gives a day/month without year and that date already passed this year, the bot rolls it into the next valid year
- when the model returns an ISO date in the past, the system coerces it to the next valid annual occurrence if that keeps it inside the one-year horizon

Examples:

- if today is `2026-01-03` and the user says `2 de enero`, the result becomes `2027-01-02`
- if today is `2026-01-03` and the user says `3 de enero`, the result stays `2026-01-03`
- if today is `2026-04-07` and the model returns `2024-04-20`, the result is coerced to `2026-04-20`

Why this exists:

- household expiry dates are future-facing by definition
- date-only mentions near year boundaries are common in speech
- LLMs and STT pipelines can occasionally emit stale years, and a freezer bot should not silently schedule reminders in the past

## Reminder Query Design

Reminder queries should reflect current inventory, not historical payload snapshots.

The current rule is:

- upcoming reminder queries only show reminders tied to active lots
- user-facing reminder text prefers the current `inventory_lot.item_name`
- `payload_json.item_name` is treated as a fallback only
- reminder kinds are rendered as human text such as `vence pronto` or `vence`, never as internal enum values like `expiry_warning`

This change was necessary because older persisted payloads could contain noisy or outdated names from earlier extraction bugs. The lot table is the authoritative source for the current item label.

## Draft Confirmation Rules

A draft being complete is not the same as a draft being persisted.

The current rule is:

- a draft remains `pending` even after all required fields are present
- it only stops being pending when the user confirms and the lot is actually written

Why:

- the confirmation turn still needs to find that draft by user
- marking it `completed` before persistence caused `Sí` replies to look like unrelated new messages
- conversationally, the transaction is not complete until the side effects exist

This is a small but important state-machine invariant: `ready to confirm` is still part of the pending state.

## Quantity Wording and Containers

The bot now distinguishes between countable items and explicit packaging.

Rules:

- `12 huevos` should surface as `12 unidades de huevos`
- `3 paquetes de galletas` should surface as `3 paquetes de galletas`, not `3 unidad de paquetes de galletas`
- if a container word such as `paquete`, `bolsa`, or `costal` is explicitly present, it stays in `item_name`
- that explicit container is enough to infer `unit='unidad'` without asking the user to restate the measurement

This keeps persistence simple while making user-facing text sound natural.

## Production Lessons

### Keep a visible activity signal

If a Telegram bot does LLM work, one `typing` pulse is not enough. Users assume the bot is dead when the signal disappears during a slow call.

The bot now maintains `sendChatAction("typing")` while it works on longer turns.

### Avoid container auto-reload in Compose by default

Running `uvicorn --reload` inside the Compose service is convenient at first, but in containerized local setups it often causes repeated app restarts because the bind-mounted workspace changes frequently.

For this project, the Compose command runs without `--reload` by default.

### Fallbacks are part of the product

If Gemini returns malformed JSON or a 5xx error, that is not just an infra problem. It is a conversational problem.

Useful production assistants need:

- safe JSON normalization
- heuristic fallback when feasible
- graceful user-facing error messages
- no poisoned DB session after processing failures

## Tradeoffs and Current Limits

These are known design tradeoffs in the current bot:

- reply keyboards instead of inline callbacks
- one active draft per user
- heuristic doubt detection instead of formal confidence scoring
- narrow domain model for lots, reminders, and recommendations
- dev routes can expose internal state if enabled without additional auth

Those are acceptable for the MVP, but they should stay explicit.

## Reusable Patterns for Other Projects

If you build another transactional assistant, the most reusable patterns here are:

- keep the LLM on interpretation, not truth
- store drafts and conversation state in the database
- classify user turns before mutating state
- extract multiple slots from every turn
- confirm only doubtful data
- make audio converge into the text flow
- keep the UI simple, but reduce typing with buttons where possible
- always plan for degraded model behavior

## Repo-Specific Notes

The most important implementation hotspots for this repo are:

- `app/services/ingestion/text_ingestion_service.py`
- `app/services/ingestion/draft_completion_service.py`
- `app/services/llm/gemini_client.py`
- `app/services/telegram/message_router.py`
- `app/templates/telegram_messages.py`

If the bot starts feeling rigid or “tonto” again, that is where to inspect first.
