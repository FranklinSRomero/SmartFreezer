# SmartFreezer

> **Asistente de Telegram para tu heladera — registro de alimentos, recordatorios, recomendaciones.**

[Read in English](README.md)

SmartFreezer te ayuda a llevar el inventario de la heladera y el freezer sin convertirlo en una planilla: le escribís o mandás un audio, y el bot se ocupa del seguimiento.

## Empezá rápido

**Necesitás:** Docker Compose, un token de bot de Telegram y, opcionalmente, una API key de Gemini.

```bash
cp .env.example .env
# Configurá TELEGRAM_BOT_TOKEN y, para las funciones con IA, GEMINI_API_KEY.
docker compose up --build
```

En otra terminal, aplicá las migraciones y comprobá que el servicio responda:

```bash
docker compose exec api alembic upgrade head
curl http://localhost:8000/health
```

Deberías recibir `{"status":"ok"}`. Para bajar todo: `docker compose down`.

> **Alternativa local:** ejecutá `make install`, levantá PostgreSQL con `make db-up`, corré `alembic upgrade head` y finalmente `make run`.

## Qué podés hacer

| Si querés… | Mandale al bot… |
| --- | --- |
| Registrar comida | `Guardá 2 kg de pollo que vencen mañana` — por texto o audio |
| Ver el inventario | `/inventario` o una pregunta en lenguaje natural |
| Controlar vencimientos | `/vence`, `/vence_hoy` o `/vence_semana` |
| Revisar recordatorios | `/recordatorios` |
| Completar un registro | Respondé la pregunta de seguimiento del bot |
| Corregir un borrador | `No, eran 30 huevos y vencen en un mes` |
| Pedir una idea de comida | `/recomendar` |

El bot guarda los alimentos por lote, admite una ubicación opcional y crea un borrador si le falta información: no inventa datos para avanzar.

## Comandos de Telegram

| Comando | Para qué sirve |
| --- | --- |
| `/start`, `/help` | Arranque, ejemplos y ayuda |
| `/auth CODIGO` | Autorizar un chat privado cuando configuraste control de acceso |
| `/agregar` | Empezar un registro nuevo |
| `/inventario` | Ver los alimentos activos |
| `/estado`, `/borradores` | Revisar el registro actual o un borrador pendiente |
| `/recordatorios` | Ver los próximos avisos |
| `/vence`, `/vence_hoy`, `/vence_semana` | Consultar vencimientos |
| `/recomendar` | Recibir una sugerencia según lo que tenés |
| `/cancelar` | Cancelar el borrador activo |

## Cómo está armado

```text
Webhook de Telegram
  → router FastAPI
  → ingreso de texto o audio
  → interpretación con Gemini + validación determinista
  → inventario, borradores y recordatorios en PostgreSQL
  → APScheduler envía los recordatorios vencidos
```

| Componente | Responsabilidad |
| --- | --- |
| FastAPI | Webhook de Telegram, health check y rutas opcionales de desarrollo |
| PostgreSQL + SQLAlchemy async | Lotes, estado conversacional, borradores y recordatorios |
| Alembic | Migraciones del esquema de datos |
| Gemini | Interpretación de lenguaje, transcripción y texto de recomendaciones |
| APScheduler | Ejecución de recordatorios en segundo plano |

El código está separado por responsabilidad: `app/api` para HTTP, `app/services` para orquestación e integraciones, `app/domain` para reglas deterministas, `app/db` para persistencia y `app/jobs` para tareas programadas.

## Configuración y acceso

Copiá `.env.example` a `.env` y completá las variables de tu entorno.

| Variable | Por qué importa |
| --- | --- |
| `TELEGRAM_BOT_TOKEN` | Permite usar la API de bots de Telegram |
| `TELEGRAM_WEBHOOK_SECRET` | Verifica los updates recibidos por webhook |
| `TELEGRAM_AUTH_CODE` | Código opcional para autorizar con `/auth` |
| `TELEGRAM_ALLOWED_CHAT_IDS`, `TELEGRAM_ALLOWED_USER_IDS` | Listas permitidas que omiten `/auth` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Interpretación y transcripción con Gemini |
| `TRANSCRIPTION_BACKEND` | Usá `gemini` normalmente; `stub` es para tests o fallback local |
| `ENABLE_DEV_ROUTES` | Habilita rutas de inspección sin autenticación; dejalo en `false` fuera de desarrollo/admin |

Sin `GEMINI_API_KEY`, desarrollo local y tests usan extractores y recomendaciones heurísticas. El endpoint principal es `POST /webhooks/telegram`; `/health` siempre está disponible.

## Principios de diseño

- **La IA interpreta; la aplicación decide.** Gemini ayuda a entender el mensaje, pero las fechas, validaciones, cambios de estado y persistencia son deterministas.
- **Mejor preguntar que adivinar.** Si falta un dato importante, se abre un borrador y se pregunta solo lo necesario.
- **Una transacción activa por persona.** Así las correcciones y confirmaciones siguen siendo predecibles.
- **El audio sigue el mismo camino que el texto.** Después de transcribirlo, se valida y completa igual que un mensaje escrito.
- **La experiencia de Telegram importa.** Teclados de respuesta y señales de progreso reducen tipeo y hacen visibles las operaciones lentas.

Para ver el razonamiento técnico y patrones reutilizables, consultá [docs/bot-design.md](docs/bot-design.md).

## Operación y chequeos

| Acción | Comando |
| --- | --- |
| Ejecutar linter | `make lint` |
| Ejecutar tests | `make test` |
| Levantar Compose | `docker compose up --build` |
| Revisar health | `curl http://localhost:8000/health` |
| Bajar el stack | `docker compose down` |

Con Compose, la API llega a PostgreSQL por `db:5432`; si corrés la API localmente, usá `localhost:5432`. El sufijo `:Z` del volumen en `docker-compose.yml` sirve para SELinux/Podman y podés quitarlo con Docker común.
