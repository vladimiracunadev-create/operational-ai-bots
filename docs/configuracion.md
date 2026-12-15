# ⚙️ Referencia de configuración

[← Índice](README.md)

Un archivo de configuración es una lista JSON de bots. Por defecto se usa `config/bots.json`; otro se indica con `--config`, antes del subcomando. Se valida entero al arrancar: si algo está mal, no se ejecuta nada.

## Bot

```json
{
  "id": "informe-diario",
  "enabled": true,
  "timeout_seconds": 120,
  "triggers": [{"type": "cron", "expr": "0 9 * * 1-5", "timezone": "America/Santiago"}],
  "actions": [{"type": "write_json", "name": "informe"}],
  "retry": {"max_attempts": 3, "delay_seconds": 5, "backoff": 2}
}
```

| Campo | Obligatorio | Por defecto | Valores |
|---|---|---|---|
| `id` | Sí | | Único. Letras, números, `_`, `.`, `-`; 1 a 80 caracteres |
| `triggers` | Sí | | 1 a 16 disparadores |
| `actions` | Sí | | 1 a 32 acciones, en orden |
| `enabled` | No | `true` | Con `false`, solo se habilita editando la configuración |
| `timeout_seconds` | No | sin límite | 1 a 86400, por intento |
| `retry` | No | 1 intento | Ver abajo |

## Disparadores

| `type` | Campos | Notas |
|---|---|---|
| `manual` | | Se lanza con `ubf run ID` |
| `event` | `event`, `where` (opcional) | `where` compara por igualdad campos de primer nivel del payload |
| `interval` | `seconds` | 1 a 31536000. Uno por bot |
| `cron` | `expr`, `timezone` (`UTC`), `misfire` (`fire_once`), `grace_seconds` (`120`) | 5 campos numéricos. Uno por bot |

### Expresiones cron

| Expresión | Significado |
|---|---|
| `*/15 * * * *` | Cada 15 minutos |
| `0 9 * * 1-5` | Lunes a viernes a las 09:00 |
| `30 3 * * 0` | Domingos a las 03:30 |
| `0 8 1,15 * *` | Días 1 y 15 a las 08:00 |

Si restringes a la vez el día del mes y el día de la semana, basta que se cumpla uno.

## Reintentos

| Campo | Por defecto | Valores |
|---|---|---|
| `max_attempts` | `1` | Entero, 1 a 10. Incluye el primer intento |
| `delay_seconds` | `5` | Entero, 1 a 86400 |
| `backoff` | `1` | 1 a 10. Multiplica la demora en cada intento |
| `max_delay_seconds` | `86400` | 1 a 86400. Tope de la demora |
| `jitter` | `0` | 0 a 1. Fracción máxima que se resta al azar |

Demora = `min(delay_seconds × backoff^(intento − 1), max_delay_seconds)`, menos el jitter.

## Acciones

| `type` | Campos | Resultado |
|---|---|---|
| `log` | `message` (hasta 1000 caracteres) | Queda en la auditoría |
| `write_json` | `name` | JSON con el evento en `artifacts/` |
| `emit` | `event`, `payload`, `copy_fields` | Evento derivado. `copy_fields` es `{"destino": "origen"}` |
| `wait` | `seconds` (0 a 3600) | Espera cancelable |
| `http_check` | `url`, `expect_status`, `request_timeout`, `emit_down`, `emit_up` | Ver [Monitoreo](../bots/02-monitoreo/README.md) |
| `csv_to_sqlite` | `name`, `source`, `table`, `columns` | Ver [ETL](../bots/03-etl/README.md) |
| `backup` | `name`, `source` | Ver [Backup](../bots/04-backup/README.md) |
| `llm` | `name`, `provider`, `task`, `source` o `fields`, `labels`, `model`, `emit`… | Ver [IA por API](../bots/05-ia-api/README.md) e [IA local](../bots/06-ia-local/README.md) |
| `file_watch` | `source`, `emit` | Ver [Archivos](../bots/07-archivos/README.md) |
| `json_watch` | `url`, `path`, `op`, `value`, `emit_alert`, `emit_ok` | Ver [Valor en una API](../bots/08-valor-api/README.md) |
| `sqlite_report` | `name`, `source`, `query`, `title`, `max_rows` | Ver [Informes](../bots/09-informes/README.md) |
| `notify` | `name`, `url_env`, `message`, `field`, `dry_run` | Ver [Notificador](../bots/10-notificador/README.md) |
| `linkedin_post` | `name`, `source`, `author`, `api_version`, `token_env`, `max_per_day`, `dry_run` | Ver [LinkedIn](../bots/11-linkedin/README.md) |
| `mastodon_like` | `name`, `instance`, `status_ids`, `token_env`, `max_per_day`, `dry_run` | Ver [Me gusta](../bots/12-me-gusta/README.md) |
| `youtube_like` | `name`, `video_ids`, `client_id_env`, `client_secret_env`, `refresh_token_env`, `max_per_day`, `dry_run`. Solo admite disparador `manual` | Ver [YouTube](../bots/14-youtube/README.md) |
| `whatsapp_notify` | `name`, `phone_number_id`, `token_env`, `to_env`, `template`, `language`, `fields`, `api_version`, `max_per_day`, `dry_run` | Ver [WhatsApp](../bots/15-whatsapp/README.md) |
| `web_visit` | `name`, `urls`, `delay_seconds` | Ver [Visitas web](../bots/13-visitas-web/README.md) |

Las claves, tokens y URLs secretas nunca van en este archivo: la config lleva el **nombre** de una variable de entorno que empieza con `UBF_`.

## Eventos que genera el motor

| Evento | Cuándo |
|---|---|
| `job.manual` | `ubf run` |
| `job.interval` | Venció un intervalo |
| `job.cron` | Venció un cron |
| `file.received` | Llegó un JSON nuevo a `inbox/` |

Un evento admite hasta 64 KiB de payload. Una cadena de eventos derivados se corta después de 8 niveles.
