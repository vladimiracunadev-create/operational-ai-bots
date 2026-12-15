# 🛠️ Instalación y uso

[← README](README.md)

## Requisitos

- Python 3.11 o superior.
- [uv](https://docs.astral.sh/uv/) es opcional: el proyecto no tiene dependencias y funciona con `python -m ubf`.

| Sistema | Cómo invocar |
|---|---|
| Linux, macOS | `python3 -m ubf` o `uv run python -m ubf` |
| Windows | `py -3 -m ubf` o `uv run python -m ubf` |
| Chromebook | Desde la terminal Linux, igual que en Linux |

Los ejemplos siguientes usan `python -m ubf`; reemplázalo según tu sistema. Las opciones globales van antes del subcomando.

## Primer arranque

```sh
python -m ubf init
python -m ubf demo
python -m ubf status
```

Los datos se crean en `.ubf/`. Para aislar una prueba: `python -m ubf --root demo-data demo`. Copia el `correlation_id` de la demo para ver la cadena completa:

```sh
python -m ubf trace ID_DE_CORRELACION
```

## Simulador

```sh
python -m ubf simular
```

Abre http://127.0.0.1:8770 y elige un bot. Corre en una carpeta temporal con servicios falsos, así que no toca `.ubf/` ni necesita claves. `python -m ubf simular 08 --consola` corre uno solo en la terminal.

## Ejecución continua y panel

```sh
python -m ubf serve
```

Abre http://127.0.0.1:8765. El servidor ejecuta el scheduler, escanea archivos y consume la cola; el panel es de solo lectura. Sin interfaz: `python -m ubf daemon`. Se detiene con Ctrl+C.

Si el equipo está apagado o el proceso no corre, no hay captura continua; al volver, se consolida un disparo por intervalo vencido.

## Operación diaria

```sh
python -m ubf run manual-report
python -m ubf emit order.created --payload '{"order_id":"O-42","status":"confirmed","amount":15000}' --id order-42
python -m ubf disable heartbeat
python -m ubf enable heartbeat
python -m ubf status
```

- Sin `daemon` ni `serve`, ejecuta `python -m ubf tick` después de enviar eventos (o `work` para procesar solo la cola).
- Para capturar un archivo, copia `examples/inbox-sample.json` a `.ubf/inbox/` y ejecuta `tick`. El original se conserva y se deduplica por nombre y SHA-256. Los productores deben escribir a un temporal y renombrarlo al terminar.
- Para cancelar un job en cola: `python -m ubf cancel ID_EJECUCION`.
- Pausar evita nuevos disparos y el consumo de trabajos en cola. No interrumpe una acción en curso ni reproduce eventos recibidos durante la pausa.

## Cron, timeouts y DLQ

[`bots/01-jobs/bots.json`](bots/01-jobs/bots.json) trae tres bots para probarlos:

```sh
python -m ubf --config bots/01-jobs/bots.json run tarea-lenta
python -m ubf --config bots/01-jobs/bots.json work
```

Mientras corre (30 segundos), desde otra terminal obtén su `id` con `status` y ejecuta `cancel ID_EJECUCION`.

Campos disponibles en la definición de un bot:

| Campo | Ejemplo | Por defecto |
|---|---|---|
| Disparador cron | `{"type":"cron","expr":"0 9 * * 1-5","timezone":"America/Santiago"}` | `timezone`: `UTC` |
| `misfire` (en el cron) | `"fire_once"` recupera con una ejecución; `"skip"` omite si el atraso supera `grace_seconds` | `fire_once`, 120 s |
| `timeout_seconds` | `30` | Sin límite |
| `retry` | `{"max_attempts":5,"delay_seconds":2,"backoff":2,"max_delay_seconds":60,"jitter":0.2}` | 1 intento, 5 s, `backoff` 1, `jitter` 0 |
| Acción `wait` | `{"type":"wait","seconds":10}` | — |

Las expresiones cron tienen 5 campos numéricos (`*`, listas, rangos y pasos). En Windows, las zonas distintas de `UTC` pueden requerir el paquete `tzdata`.

Ejecuciones que agotaron sus intentos:

```sh
python -m ubf dlq list
python -m ubf dlq retry ID_EJECUCION
python -m ubf dlq discard ID_EJECUCION
```

## Tipos de bot

Los 15 bots tienen cada uno su carpeta y un laboratorio paso a paso en [bots/](bots/README.md).

## Webhook local

Sin token, el POST queda deshabilitado.

Bash (macOS o Linux):

```sh
export UBF_WEBHOOK_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m ubf serve
```

PowerShell:

```powershell
$env:UBF_WEBHOOK_TOKEN = [guid]::NewGuid().ToString('N')
python -m ubf serve
```

En una segunda terminal, carga el mismo token y ejecuta `python examples/send_event.py`. `/api/trace` y `/api/events` requieren token; el panel y `/api/status` son de lectura sin autenticación. Más en [SECURITY](SECURITY.md).
