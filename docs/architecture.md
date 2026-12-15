# 🏗️ Arquitectura y modelo operativo

[← Índice](README.md)

| Entidad | Responsabilidad |
|---|---|
| Bot | Definición declarativa de disparadores y acciones |
| Trigger | Condición de activación: manual, intervalo o evento |
| Evento | Hecho inmutable con id, tipo, origen, payload y correlación |
| Run | Instancia de ejecución de un bot para un evento |
| Step | Acción completada con checkpoint y resultado |
| Worker | Consume trabajos disponibles y ejecuta acciones |
| Schedule | Próxima fecha de un intervalo, persistida |
| Audit | Traza de captura, control, ejecución y errores |

```mermaid
flowchart TD
  A[CLI / webhook / archivo / scheduler] --> B[Captura y validación]
  B --> C[(SQLite eventos)]
  C --> D[Reglas y filtros]
  D --> E[(Cola de runs)]
  E --> F[Worker]
  F --> G[Acción permitida]
  G --> H[(Checkpoint y auditoría)]
  G --> I[Artefacto JSON]
  G --> J[Evento derivado]
  J --> B
```

## Contrato de eventos

`type` y `source` son identificadores de 1–80 caracteres; `payload` es objeto JSON de hasta 64 KiB, `id` identifica la deduplicación, `correlation_id` agrupa hechos relacionados, `parent_id` se asigna internamente cuando una acción emite un evento derivado. Eventos externos pueden compartir un correlation_id sin afirmar causalidad. Un ID repetido con distinto contenido se rechaza. El payload guardado es JSON textual. Un mismo bot no se encola dos veces por evento aunque coincidan varias reglas. Los filtros son igualdad de campos de primer nivel (no expresiones arbitrarias).

`emit` puede incluir `copy_fields` (mapa de clave de salida a clave de entrada; omite las ausentes, sobrescribe el valor estático si coincide). La demo usa order_id y amount, de modo que las acciones quedan relacionadas por negocio y causalidad.

## Estados y garantías

`queued` → `running` → `succeeded` o `failed`; un error recuperable retorna a `queued` con demora; el operador puede cancelar desde `queued`. El lease vence tras 60 segundos y se renueva al completar cada acción. Un lease vencido consume el intento. El worker no vuelve a ejecutar pasos ya registrados. Las escrituras JSON usan reemplazo atómico y nombre estable; una interrupción entre el archivo y el commit puede repetir la escritura, pero no producir un segundo archivo final. Los eventos derivados se insertan junto al checkpoint en una transacción SQLite. No implica exactly-once para futuros servicios externos. Los ciclos causales terminan al superar profundidad 8, aunque el límite no sustituye cuotas de producción. Los intervalos se consolidan tras interrupciones. Las definiciones de runs se conservan como snapshots; cambios de configuración requieren reiniciar procesos de larga duración. Los controles runtime se conservan en SQLite. Los bots configurados con enabled=false requieren editar su configuración para habilitarlos.

## Extensión prevista

Separar interfaces Source, Trigger, Action, Scheduler, Worker, EventStore, JobStore, Policy y Observer cuando existan varios casos reales. Plugin = integración instalable con contrato; skill = procedimiento reutilizable; bot = automatización; agente = selección de acciones según objetivos; harness = límites, herramientas, permisos y evaluación. Ninguno debe saltarse políticas ni acceder directamente a datos de otros bots. Integraciones futuras con MCP, n8n, Ollama, sistemas de colas y schedulers deberán ser opcionales.

## Riesgos de operación

El demo usa acciones locales de duración breve; no añadir acciones largas sin heartbeat independiente, timeouts y cancelación cooperativa. SQLite y el servidor HTTP estándar son para laboratorio/local. El panel no autentica lectura; no exponerlo a redes. No hay rotación de logs ni límites globales, los archivos inválidos pueden repetir auditorías y el almacenamiento crece. No almacenar datos reales hasta implementar controles de privacidad, retención, cuotas, autorización, backups y recuperación comprobada. El directorio debe ser de confianza; no compartirlo con usuarios no confiables. La captura por polling no es un observador de filesystem en tiempo real. Escribir JSON de forma atómica, con tamaño bastante inferior a 64 KiB para permitir metadatos.
