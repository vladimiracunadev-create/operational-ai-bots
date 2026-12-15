# Changelog

## 0.5.0
- Dos bots nuevos, de 13 a 15: me gusta en YouTube (`youtube_like`, solo activación manual) y aviso por WhatsApp (`whatsapp_notify`, Cloud API oficial con plantillas).
- Simulador de los 15 bots, en el navegador o en la terminal: `ubf simular`.
- [Landing page](https://vladimiracunadev-create.github.io/operational-ai-bots/) con demo grabada desde el simulador.
- Nueva guía de autorización, seguridad y prohibiciones por red, incluida la conexión con Slack y Discord.
- Nueva guía de costos de API y elección de canal de aviso.
- Sección «Seguridad y prohibiciones» en la ficha de cada bot.
- 110 pruebas.

## 0.4.0
- Nueve tipos de bot nuevos, de 4 a 13: IA por API (Claude), IA local (Ollama y compatibles), vigilante de archivos, vigilante de un valor en una API, informes desde SQLite, notificador por webhook, publicador en LinkedIn, me gusta en Mastodon y visitador de páginas.
- Acciones nuevas: `llm`, `file_watch`, `json_watch`, `sqlite_report`, `notify`, `linkedin_post`, `mastodon_like`, `web_visit`.
- Guía de producción y guía de uso responsable.
- Cada ficha de bot explica qué lo activa y cómo se despliega, con esquema de arquitectura.
- 96 pruebas.
- El repositorio pasa a llamarse `operational-ai-bots` (antes `universal-bot-framework`). El comando sigue siendo `ubf`.
- Bots reorganizados por tipo en `bots/01-jobs` a `bots/04-backup`; los ejemplos de `examples/bots-v0*.json` se movieron ahí.
- Nueva página de conceptos: bot, agente, skill y plugin.
- Documentación ampliada: diagramas SVG, referencia de configuración, referencia de la CLI y solución de problemas.

## 0.3.0
- Catálogo de bots: `http_check` (alerta por cambio de estado), `csv_to_sqlite` (validación y reporte de filas) y `backup` (ZIP verificado por SHA-256).
- Fichas con laboratorio reproducible en `docs/bots/` y ejemplos en `examples/bots-v03.json`.
- Nueva carpeta `<root>/data/` para los orígenes de las acciones.
- 51 pruebas.

## 0.2.0
- Disparador `cron` de 5 campos con zona horaria y política de misfire (`fire_once` o `skip`).
- `timeout_seconds` por intento, heartbeat de lease y cancelación de ejecuciones en curso.
- Reintentos con backoff, tope y jitter; DLQ con `dlq list`, `retry` y `discard`.
- Acción `wait` cooperativa y bots de ejemplo en `examples/bots-v02.json`.
- 37 pruebas, incluidas muerte de proceso, workers concurrentes y migración de una base 0.1.
- Documentación reorganizada: README visual, guía de instalación, índice, plan, seguridad, soporte y guía de contribución.
- CI en GitHub Actions: pruebas y demo en Python 3.11, 3.12 y 3.13.

## 0.1.0
- Runtime local, scheduler, cola SQLite, CLI y panel HTTP local.
- Captura de eventos, archivos, filtros, correlación, checkpoints y acciones declarativas.
- Cinco bots de ejemplo, pruebas, documentación, propuesta SQL Server y prompt maestro.
