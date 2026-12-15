# Universal Bot Framework · 0.1.0

Motor local de automatización, inspirado en los Jobs de SQL Server Agent. No necesita IA, Internet, Docker ni servicios de pago. Código Python 3.11+ y SQLite; licencia MIT. Es una base funcional de laboratorio, no un servicio de producción.

## Arranque (desde la raíz extraída)

```sh
uv run python -m ubf init
uv run python -m ubf demo
uv run python -m ubf status
uv run python -m unittest discover -s tests -v
```

También funciona con `python -m ubf` sin uv. En Windows puede usarse `py -3 -m ubf` si Python está instalado. En Chromebook, usar la terminal Linux. Los datos se crean en `.ubf/`; para aislar pruebas: `python -m ubf --root demo-data demo`. Las opciones globales van antes del subcomando.

La demo simula un pedido confirmado y realmente escribe dos archivos JSON, registra dos eventos relacionados, activa dos bots y ejecuta cinco acciones. No envía correos ni llama servicios externos. Copia el `correlation_id` de la salida para ver la cadena:

```sh
python -m ubf trace ID_DE_CORRELACION
```

## Ejecución continua y panel

```sh
python -m ubf serve
```

Abrir http://127.0.0.1:8765 desde el equipo local. El servidor ejecuta el scheduler, escanea archivos y consume la cola periódicamente; el panel es de solo lectura. Alternativa sin interfaz: `python -m ubf daemon`. Detener con Ctrl+C. No instalar como servicio automáticamente. Si la máquina está apagada o el proceso no se ejecuta, no hay captura continua; al regresar, se consolida un disparo por intervalo vencido.

En otra terminal:

```sh
python -m ubf run manual-report
python -m ubf emit order.created --payload '{"order_id":"O-42","status":"confirmed","amount":15000}' --id order-42
python -m ubf disable heartbeat
python -m ubf enable heartbeat
python -m ubf status
```

Sin daemon ni serve, usar `python -m ubf tick` después de enviar eventos (o `work` para ejecutar solo la cola). Para capturar un archivo, copiar `examples/inbox-sample.json` a `.ubf/inbox/` y ejecutar `tick`. El archivo original se conserva; se deduplica por nombre y SHA-256. Los productores deben escribir a un temporal y renombrarlo al terminar. Para cancelar un job en cola: `python -m ubf cancel ID_EJECUCION`. Pausar evita nuevos disparos y el consumo de trabajos en cola; no interrumpe una acción en curso ni reproduce eventos recibidos durante la pausa.

## Webhook real (solo loopback)

En Bash, macOS o Linux:

```sh
export UBF_WEBHOOK_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m ubf serve
```

En PowerShell: `$env:UBF_WEBHOOK_TOKEN = [guid]::NewGuid().ToString('N')` y después `python -m ubf serve`. Usa el mismo token en el cliente. No guardar secretos en Git. Sin token, el POST queda deshabilitado. En una segunda terminal, cargar el token correspondiente y usar el ejemplo `python examples/send_event.py`. El panel y `/api/status` son de lectura local sin autenticación; `/api/trace` y `/api/events` requieren token. No publicar el servidor ni usar datos sensibles en un equipo compartido.

## Qué está implementado

- Definiciones JSON validadas, filtros exactos de campos, activación manual, intervalos, eventos CLI/webhook y archivos JSON.
- Cola y estado persistente SQLite, control de bots, cancelación en cola, reintentos, recuperación de lease vencido, checkpoints por acción, deduplicación por ID de evento.
- Acciones permitidas: log, escribir JSON en artifacts, emitir evento con campos heredados. Correlación y padre causal, límite de profundidad; auditoría de captura, ejecución y errores.
- Panel web de lectura y CLI operativa. Ejemplos y pruebas automatizadas. 

## Qué NO está implementado

Conectores reales SQL Server, redes sociales, correo, IA, RPA, cron calendario, GUI de edición, servicios cloud, gestión de usuarios, ejecución distribuida, almacenamiento cifrado, observabilidad externa, retención automática y alta disponibilidad. El diseño incluye rutas de integración, no simula que estén disponibles. No existe ejecución arbitraria de comandos o código recibido. La persistencia es local; no promete exactamente una vez para efectos externos. El runtime debe correr bajo una cuenta dedicada y un directorio de confianza. Los payloads quedan almacenados; usar solo datos de prueba. No hay envío externo de notificaciones.

## Documentación

- [Diseño, eventos y contratos](docs/architecture.md)
- [Integración SQL Server: propuesta](integrations/sql-server/README.md)
- [Ruta de aprendizaje y ampliaciones](learning-path/README.md)
- [Prompt maestro](PROMPT_MAESTRO.md)
- [Resultados de validación](VALIDACION.md)
