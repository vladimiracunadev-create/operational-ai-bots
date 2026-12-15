# 🏗️ Arquitectura y modelo operativo

[← Índice](README.md)

| Entidad | Responsabilidad |
|---|---|
| Bot | Definición declarativa de disparadores y acciones |
| Trigger | Condición de activación: manual, intervalo, cron o evento |
| Evento | Hecho inmutable con id, tipo, origen, payload y correlación |
| Run | Instancia de ejecución de un bot para un evento |
| Step | Acción completada con checkpoint y resultado |
| Worker | Consume trabajos disponibles y ejecuta acciones |
| Schedule | Próxima fecha de un intervalo, persistida |
| Audit | Traza de captura, control, ejecución y errores |

![De un disparador a una acción auditada](assets/arquitectura.svg)

## Contrato de eventos

`type` y `source` son identificadores de 1–80 caracteres; `payload` es objeto JSON de hasta 64 KiB, `id` identifica la deduplicación, `correlation_id` agrupa hechos relacionados, `parent_id` se asigna internamente cuando una acción emite un evento derivado. Eventos externos pueden compartir un correlation_id sin afirmar causalidad. Un ID repetido con distinto contenido se rechaza. El payload guardado es JSON textual. Un mismo bot no se encola dos veces por evento aunque coincidan varias reglas. Los filtros son igualdad de campos de primer nivel (no expresiones arbitrarias).

`emit` puede incluir `copy_fields` (mapa de clave de salida a clave de entrada; omite las ausentes, sobrescribe el valor estático si coincide). La demo usa order_id y amount, de modo que las acciones quedan relacionadas por negocio y causalidad.

## Estados y garantías

![Ciclo de vida de una ejecución](assets/ciclo-ejecucion.svg)

`queued` → `running` → `succeeded` o `failed`; un error recuperable retorna a `queued` con demora; el operador puede cancelar desde `queued`. El lease vence tras 60 segundos y se renueva al completar cada acción. Un lease vencido consume el intento. El worker no vuelve a ejecutar pasos ya registrados. Las escrituras JSON usan reemplazo atómico y nombre estable; una interrupción entre el archivo y el commit puede repetir la escritura, pero no producir un segundo archivo final. Los eventos derivados se insertan junto al checkpoint en una transacción SQLite. No implica exactly-once para futuros servicios externos. Los ciclos causales terminan al superar profundidad 8, aunque el límite no sustituye cuotas de producción. Los intervalos se consolidan tras interrupciones. Las definiciones de runs se conservan como snapshots; cambios de configuración requieren reiniciar procesos de larga duración. Los controles runtime se conservan en SQLite. Los bots configurados con enabled=false requieren editar su configuración para habilitarlos.

## Ejecución controlada (0.2)

- **Cron:** la próxima fecha se persiste en `cron_schedules`. Una hora local inexistente por cambio de hora se omite y una repetida dispara una vez.
- **Heartbeat:** el worker renueva el lease antes de cada acción y cada 0,5 s durante `wait`. En esos mismos puntos revisa la cancelación y el `timeout_seconds` del intento.
- **Cancelación:** en cola es inmediata; en `running` se guarda `cancel_requested` y el worker pasa la ejecución a `cancelled` en su siguiente punto de control. Si el proceso murió, se resuelve al vencer el lease.
- **Reintentos:** la demora es `min(delay_seconds × backoff^(intento−1), max_delay_seconds)`, reducida al azar hasta en la fracción `jitter`.
- **DLQ:** son las ejecuciones en `failed`. `dlq retry` las devuelve a `queued` conservando sus checkpoints; `dlq discard` las pasa a `discarded`.
- **Compatibilidad:** una base creada con 0.1 se migra al abrirla (columna `cancel_requested`) y las definiciones 0.1 conservan su comportamiento.

## Acciones del catálogo (0.3)

`http_check`, `csv_to_sqlite` y `backup` viven en `ubf/actions.py`. Su parte larga corre fuera de la transacción SQLite, con heartbeat; el resultado, el checkpoint y el posible evento derivado se confirman después en una sola transacción. Si el proceso muere entre medio, el reintento repite la acción: los artefactos tienen nombre estable y se publican con reemplazo atómico, y una consulta HTTP puede repetirse. El último estado de cada URL se guarda en la tabla `checks`.

## Acciones hacia afuera (0.4 y 0.5)

Viven en `ubf/social.py`. Comparten tres reglas: `dry_run` por defecto, secretos leídos del entorno y un registro en la tabla `outbound` que aplica el tope diario y evita repetir. Qué pasa ante un resultado incierto depende de si repetir es inocuo: un me gusta se puede reintentar; un mensaje de WhatsApp o una publicación no se reenvían solos. `youtube_like` se valida además a nivel de bot: la config no carga si tiene un disparador distinto de `manual`.

## Simulador (0.5)

`ubf/simulador.py` crea por escenario una carpeta temporal y un `Runtime` normal, carga el `bots.json` del catálogo, fuerza `dry_run` y apunta URLs a un servidor falso en loopback. No hay un motor paralelo: lo que se ve es lo que hace el código. La landing (`docs/index.html`) muestra corridas grabadas con él.

## Extensión prevista

Separar interfaces Source, Trigger, Action, Scheduler, Worker, EventStore, JobStore, Policy y Observer cuando existan varios casos reales. Plugin = integración instalable con contrato; skill = procedimiento reutilizable; bot = automatización; agente = selección de acciones según objetivos; harness = límites, herramientas, permisos y evaluación. Ninguno debe saltarse políticas ni acceder directamente a datos de otros bots. Integraciones futuras con MCP, n8n, Ollama, sistemas de colas y schedulers deberán ser opcionales.

## Riesgos de operación

El demo usa acciones locales de duración breve; las acciones largas nuevas deben llamar al heartbeat periódicamente para que el lease, el timeout y la cancelación funcionen. `serve` usa un solo hilo: una acción larga bloquea el panel mientras dura. SQLite y el servidor HTTP estándar son para laboratorio/local. El panel no autentica lectura; no exponerlo a redes. No hay rotación de logs ni límites globales, los archivos inválidos pueden repetir auditorías y el almacenamiento crece. No almacenar datos reales hasta implementar controles de privacidad, retención, cuotas, autorización, backups y recuperación comprobada. El directorio debe ser de confianza; no compartirlo con usuarios no confiables. La captura por polling no es un observador de filesystem en tiempo real. Escribir JSON de forma atómica, con tamaño bastante inferior a 64 KiB para permitir metadatos.
