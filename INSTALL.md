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
