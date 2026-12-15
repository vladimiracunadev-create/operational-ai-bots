# 🧪 Validación

[← README](README.md)

## Versión 0.5.0

Entorno local: Linux (Chromebook), Python 3.13.5. 110 pruebas exitosas.

| Qué | Cómo se comprobó |
|---|---|
| YouTube y WhatsApp | Laboratorio real por CLI **en simulación** (`dry_run`); las llamadas, con tests sobre respuestas simuladas según la documentación oficial |
| Simulador | Los 15 escenarios corren sin errores, por test y por CLI; la interfaz se probó en un navegador |
| Landing | Revisada en un navegador a 1280 y 375 px de ancho |
| Costos | Leídos de las páginas oficiales el 15 de diciembre de 2026; las tarifas por mensaje de WhatsApp no se incluyen |

**No se probó** contra YouTube ni WhatsApp reales, ni contra los demás servicios externos. El simulador no sustituye esa prueba: sus servicios son falsos.

## Versión 0.4.0

Entorno local: Linux (Chromebook), Python 3.13.5. 96 pruebas exitosas.

| Qué | Cómo se comprobó |
|---|---|
| Archivos, valor en una API, informes, visitas web | Laboratorio real por CLI, contra carpetas, bases y servidores locales |
| Notificador, LinkedIn, me gusta | Laboratorio real por CLI **en simulación** (`dry_run`); el envío, con tests contra un servidor simulado |
| IA local | Laboratorio real contra el servidor simulado incluido en el bot |
| IA por API | Tests contra un servidor simulado; por CLI, el caso sin clave |
| Activación por webhook | `serve` real: token malo 401, token bueno 202 y bot ejecutado, mismo `id` repetido una sola ejecución |

**No se probó** contra la API de Claude, un modelo real en Ollama, LinkedIn, una instancia de Mastodon ni un webhook de Slack o Discord. Tampoco se ejecutó la unidad de systemd de la guía de producción, ni se probó en Windows o macOS.

## Versión 0.3.0

Entorno local: Linux (Chromebook), Python 3.13.5. 51 pruebas exitosas. Por CLI se comprobó: un servidor local arriba, caído, aún caído y recuperado (una alerta y un aviso, sin repetir); el CSV de ejemplo con 3 filas cargadas y 1 rechazada; y un backup cuyo ZIP pasó `python -m zipfile -t`.

No se probó contra servicios de Internet, con archivos de varios GB, ni en Windows o macOS.

## Versión 0.2.0

Entorno local: Linux (Chromebook), Python 3.13.5. `python -m unittest discover -s tests -v`: 37 pruebas exitosas, incluidas cron con cambio de hora en America/Santiago, un proceso terminado con `os._exit` tras tomar un job, tres workers sobre la misma base y la apertura de una base con el esquema 0.1.

Además se probó por CLI: cancelación desde otro proceso de una ejecución en curso, y tres intentos con timeout que terminaron en la DLQ y se reencolaron con `dlq retry`.

No se comprobó en Windows ni macOS, ni con el equipo suspendido o con cambios del reloj del sistema.

## Versión 0.1.0

Entorno efectivo: Linux, Python 3.13.5, SQLite de la biblioteca estándar. Se ejecutó `python -m unittest discover -s tests -v`: 10 pruebas exitosas (cadena causal, propagación de campos, deduplicación y filtros, pausa/cancelación, persistencia de intervalos, captura de archivos, reintentos y checkpoints, recuperación de lease, validación y límite causal).

Se ejecutó `uv run python -m ubf --root /tmp/ubf-uv-check demo` y una demo previa con Python directo: dos eventos, dos ejecuciones, cinco acciones; dos archivos JSON finales. Se probó HTTP en loopback con puerto temporal: panel 200, POST no autenticado 401, POST autenticado 202 y traza con dos eventos, dos ejecuciones exitosas y cinco acciones. No se enviaron notificaciones reales ni se accedió a servicios externos.

No se comprobó en Windows, macOS, ChromeOS, SQL Server real o servicios externos; la portabilidad es una meta de diseño, no una certificación. No es una auditoría de seguridad ni de escalabilidad.
