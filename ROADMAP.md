# 🗺️ Plan

## ✅ Disponible en 0.1.0

- Runtime local con scheduler por intervalos, cola SQLite, CLI y panel de lectura.
- Eventos por CLI, webhook local y archivos; filtros, correlación y checkpoints.

## ✅ Disponible en 0.2.0

- Cron con zona horaria y políticas de misfire.
- Timeouts, heartbeat y cancelación cooperativa.
- Reintentos con backoff y jitter, y cola de fallidos (DLQ).

## ✅ Disponible en 0.3.0

- Catálogo de bots: monitoreo, ETL y backup, con fichas y laboratorios.

## 🧭 Siguiente

- [ ] **0.4** Manager con autenticación y conectores externos

## 🔭 Por explorar (no implementado)

Sin fechas comprometidas. El detalle está en el [prompt maestro](PROMPT_MAESTRO.md) y la [ruta de aprendizaje](learning-path/README.md).

- [ ] Conectores opcionales, empezando por outbox de SQL Server
- [ ] Manager con administración de bots y autenticación
- [ ] Retención, backups y observabilidad
- [ ] Pruebas en Windows, macOS y ChromeOS
