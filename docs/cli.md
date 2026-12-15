# ⌨️ Referencia de la CLI

[← Índice](README.md)

Forma general: `python -m ubf [--root CARPETA] [--config ARCHIVO] COMANDO`. Las dos opciones van **antes** del comando.

| Opción | Por defecto | Qué es |
|---|---|---|
| `--root` | `.ubf` | Carpeta de trabajo: base de datos, `inbox/`, `data/`, `artifacts/` |
| `--config` | `config/bots.json` | Definición de los bots |

## Comandos

| Comando | Qué hace |
|---|---|
| `init` | Crea la carpeta de trabajo y valida la configuración |
| `demo` | Emite un pedido de ejemplo, lo procesa y muestra la traza |
| `status` | Bots, últimas 100 ejecuciones y próximas fechas programadas |
| `run BOT [--payload JSON]` | Encola un bot que tenga disparador `manual` |
| `emit TIPO [--payload JSON] [--id ID] [--correlation ID]` | Registra un evento. Repetir el mismo `--id` con los mismos datos no lo duplica |
| `work [--limit N]` | Procesa la cola (hasta 100 ejecuciones por defecto) |
| `tick` | Revisa horarios, lee `inbox/` y procesa la cola, una vez |
| `daemon [--poll S]` | Hace `tick` cada S segundos (2 por defecto) hasta Ctrl+C |
| `serve [--port P] [--poll S]` | Igual que `daemon`, más el panel en `127.0.0.1:8765` |
| `enable BOT`, `disable BOT` | Reactiva o pausa un bot |
| `cancel ID_EJECUCION` | Cancela en cola de inmediato; en curso, en el siguiente punto de control |
| `dlq list` | Ejecuciones que agotaron sus intentos |
| `dlq retry ID_EJECUCION` | Las devuelve a la cola, conservando los pasos completados |
| `dlq discard ID_EJECUCION` | Las saca de la DLQ |
| `simular [NN] [--consola] [--port P]` | Simulador de los bots del catálogo, en `127.0.0.1:8770` o en la terminal. No usa `--root` ni `--config` |
| `trace ID_CORRELACION` | Eventos, ejecuciones, acciones y auditoría de una cadena |

## Qué ID usar

- `run` y `emit` imprimen un `event_id`. Ese es el que se pasa a `trace`.
- `cancel` y `dlq` reciben el `id` de la **ejecución**, que se ve en `status` o en `dlq list`.
