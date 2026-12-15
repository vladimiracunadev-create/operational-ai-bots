<div align="center">

<img src="docs/assets/portada.svg" alt="Operational AI Bots: quince tipos de bot sobre un motor común auditable" width="100%">

# 🤖 Operational AI Bots

### Laboratorio de bots de amplio rango: operación, datos, IA y redes, en tu propio equipo y con cada paso auditable

Un solo motor para construir, ejecutar y estudiar distintos tipos de bot: programados, reactivos y operados a mano. Bots declarados en JSON, cola persistente en SQLite
y trazabilidad de punta a punta. **El motor funciona sin IA, sin Internet, sin Docker y sin servicios de pago; la IA es un paso opcional, local o por API.**

[![CI](https://github.com/vladimiracunadev-create/operational-ai-bots/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/vladimiracunadev-create/operational-ai-bots/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.5.0-8957e5?logo=github)](CHANGELOG.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Sin dependencias](https://img.shields.io/badge/dependencias-0-2da44e)](pyproject.toml)
[![Madurez](https://img.shields.io/badge/madurez-laboratorio-bf8700)](ROADMAP.md)
[![Made in Chile](https://img.shields.io/badge/made_in-Chile-d52b1e)](https://github.com/vladimiracunadev-create)

[**🌍 Sitio web y demo**](https://vladimiracunadev-create.github.io/operational-ai-bots/) · [**🚀 Inicio rápido**](#-inicio-rápido) · [**🧭 Cómo funciona**](#-cómo-funciona) · [**🧰 Tipos de bot**](bots/README.md) · [**🏭 Producción**](docs/produccion.md) · [**🛡️ Uso responsable**](docs/uso-responsable.md) · [**🌐 Redes**](docs/redes.md) · [**💰 Costos**](docs/costos-y-canales.md) · [**📦 Qué incluye**](#-qué-incluye) · [**⚠️ Límites**](#️-límites-honestos) · [**📖 Documentación**](#-documentación) · [**🗺️ Plan**](ROADMAP.md) · [**🤝 Contribuir**](CONTRIBUTING.md)

</div>

---

## 🚀 Inicio rápido

Requiere Python 3.11+ y, de preferencia, [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/vladimiracunadev-create/operational-ai-bots.git
cd operational-ai-bots
uv run python -m ubf init
uv run python -m ubf demo
```

| Quiero… | Comando |
|---|---|
| Ver el estado de bots y ejecuciones | `uv run python -m ubf status` |
| Lanzar un bot a mano | `uv run python -m ubf run manual-report` |
| Seguir una cadena de eventos | `uv run python -m ubf trace ID_DE_CORRELACION` |
| Usar el panel en `http://127.0.0.1:8765` | `uv run python -m ubf serve` |
| Correr sin interfaz | `uv run python -m ubf daemon` |
| Ver las ejecuciones que fallaron (DLQ) | `uv run python -m ubf dlq list` |
| Correr las pruebas | `uv run python -m unittest discover -s tests -v` |

La demo simula un pedido confirmado: registra dos eventos relacionados, activa dos bots, ejecuta cinco acciones y escribe dos archivos JSON. No envía correos ni llama servicios externos. Instalación por sistema, webhook y operación diaria: [INSTALL](INSTALL.md).

## 🎮 Simulador

¿Quieres verlos funcionar antes de leer nada? Míralos en el [sitio web](https://vladimiracunadev-create.github.io/operational-ai-bots/#demo), o córrelos tú:

```bash
python3 -m ubf simular
```

Abre `http://127.0.0.1:8770` y elige un bot. Cada escenario usa **el motor real y el `bots.json` real**, con servicios falsos en tu propia máquina: se cae un sitio y vuelve, baja un precio, alguien altera un contrato. Sin cuentas, sin claves y sin que salga nada a internet. En terminal: `python3 -m ubf simular --consola`.

## 🧰 Tipos de bot

Quince bots listos, cada uno con su explicación, su laboratorio y su esquema de producción. [Ver el índice](bots/README.md).

| | Bot | Qué hace |
|---|---|---|
| **Operación** | [⏱️ Jobs](bots/01-jobs/README.md) | Tareas por cron, intervalo, evento o a mano, con reintentos y DLQ |
| | [📡 Monitoreo](bots/02-monitoreo/README.md) | Avisa cuando una web cae y cuando vuelve |
| | [💾 Backup](bots/04-backup/README.md) | Comprime una carpeta y verifica cada archivo por SHA-256 |
| | [🗂️ Archivos](bots/07-archivos/README.md) | Dice qué cambió en una carpeta desde la última vez |
| **Datos** | [🔄 ETL](bots/03-etl/README.md) | Valida un CSV, lo carga a SQLite y reporta las filas malas |
| | [📈 Valor en una API](bots/08-valor-api/README.md) | Avisa cuando un precio o un stock cruza un umbral |
| | [📊 Informes](bots/09-informes/README.md) | Convierte una consulta SQL en un informe, en solo lectura |
| **Con IA** | [🧠 IA por API](bots/05-ia-api/README.md) | Clasifica tickets de texto libre con la API de Claude |
| | [🏠 IA local](bots/06-ia-local/README.md) | Resume documentos con Ollama; nada sale de tu equipo |
| **Hacia afuera** | [🔔 Notificador](bots/10-notificador/README.md) | Manda avisos a Slack, Discord u otro webhook |
| | [💼 LinkedIn](bots/11-linkedin/README.md) | Publica un texto tuyo por la API oficial |
| | [🐘 Me gusta en Mastodon](bots/12-me-gusta/README.md) | Marca las publicaciones que tú listaste, con tope diario |
| | [🌐 Visitas web](bots/13-visitas-web/README.md) | Revisa tus páginas, respetando `robots.txt` |
| | [▶️ Me gusta en YouTube](bots/14-youtube/README.md) | Me gusta a videos que elegiste; solo se lanza a mano |
| | [💬 WhatsApp](bots/15-whatsapp/README.md) | Aviso al teléfono con una plantilla aprobada por Meta |

> [!WARNING]
> Algunos de estos bots se pueden usar mal. Vienen con simulación por defecto y topes, y hay una [guía de uso responsable](docs/uso-responsable.md). Antes de conectarlos a una cuenta real, lee [autorización, seguridad y prohibiciones por red](docs/redes.md) y [cuánto cuesta cada uno](docs/costos-y-canales.md).

## ⚡ Qué activa a un bot, y cómo llega a producción

Lo interesante de un bot es que nadie tiene que acordarse de correrlo: lo activa el reloj, otro bot, un archivo que llega o un sistema que llama por HTTP.

![Arquitectura de producción: medios de activación, servidor con proxy, worker y SQLite, y salidas](docs/assets/produccion.svg)

Paso a paso, con systemd, secretos, webhooks y checklist: [**guía de producción**](docs/produccion.md).

## 🧩 Bot, agente, skill o plugin

| | Su trabajo | Ejemplo |
|---|---|---|
| 🤖 **Bot** | Hace algo cuando se cumple una condición | Revisa cada 5 minutos si una web responde |
| 🧠 **Agente** | Decide qué hacer para lograr un objetivo | Averigua por qué se cayó |
| 📘 **Skill** | Sabe cómo se hace una tarea | El procedimiento para diagnosticar una caída |
| 🔌 **Plugin** | Empaqueta capacidades para instalarlas | Un kit con esas skills y sus conexiones |

Este repositorio complementa a los otros tres: un bot puede poner un modelo de IA en medio, por API ([bot 05](bots/05-ia-api/README.md)) o local ([bot 06](bots/06-ia-local/README.md)). [Explicación completa](docs/conceptos.md).

## 🧭 Cómo funciona

![Un disparador crea un evento, el evento entra a una cola en SQLite y un worker ejecuta las acciones y deja auditoría](docs/assets/arquitectura.svg)

Cada ejecución pasa por estados conocidos, y siempre se puede saber en cuál está:

![Estados de una ejecución: queued, running, succeeded, failed, cancelled y discarded](docs/assets/ciclo-ejecucion.svg)

- **Declarativo:** los bots se definen en [`config/bots.json`](config/bots.json). No se ejecuta código ni comandos recibidos.
- **Persistente:** cola y estado en SQLite, reintentos, recuperación de lease vencido y checkpoints por acción.
- **Controlable:** timeout por intento, cancelación en curso y cola de fallidos (DLQ) con reencolado.
- **Trazable:** cada evento lleva correlación y padre causal, con límite de profundidad para cortar ciclos.

## 📦 Qué incluye

| Área | Implementado |
|---|---|
| Disparadores | Manual, intervalos, cron con zona horaria y política de misfire, eventos por CLI o webhook local, archivos JSON |
| Filtros | Igualdad exacta de campos de primer nivel |
| Acciones | `log`, `write_json`, `emit` con campos heredados, `wait` cooperativa, `http_check`, `csv_to_sqlite`, `backup`, `file_watch`, `json_watch`, `sqlite_report`, `llm`, `notify`, `linkedin_post`, `mastodon_like`, `youtube_like`, `whatsapp_notify`, `web_visit` |
| Resiliencia | Reintentos con backoff y jitter, timeouts, heartbeat de lease, DLQ |
| Control | Pausar, reactivar, cancelar en cola o en curso, deduplicación por ID de evento |
| Interfaces | CLI operativa, panel web de solo lectura y simulador de los 15 bots |

## ⚠️ Límites honestos

- **Es un laboratorio**: todavía no es un servicio de producción ni de alta disponibilidad.
- **Timeout y cancelación son cooperativos**: se revisan entre acciones y durante `wait`; no matan una acción a la mitad.
- **Las integraciones con terceros** (API de Claude, Ollama, LinkedIn, Mastodon, YouTube, WhatsApp, Slack, Discord) están probadas con servidores simulados, todavía no contra los servicios reales. Ver [VALIDACION](VALIDACION.md).
- **No hay conectores** de correo, bases de datos externas ni RPA. Tampoco editor gráfico.
- **No promete exactamente una vez** para efectos externos.
- **El panel y `/api/status` no piden autenticación.** Es para loopback; no lo expongas a una red.
- **Los payloads se guardan sin cifrar** y no hay retención automática. Usa solo datos de prueba.
- **Probado en Linux.** Windows, macOS y ChromeOS son metas de diseño; ver [VALIDACION](VALIDACION.md).

## 🗂️ Estructura

```text
ubf/              Runtime, CLI y servidor HTTP local
bots/             Tipos de bot: cada uno con su config y su laboratorio
config/           Bots de la demo
examples/         Cliente de webhook y archivo de ejemplo
integrations/     Propuestas de integración
tests/            Pruebas con unittest
docs/             Arquitectura e índice de documentación
learning-path/    Ruta de aprendizaje y ampliaciones
```

## 📖 Documentación

[**Índice**](docs/README.md) · [Instalación y uso](INSTALL.md) · [Configuración](docs/configuracion.md) · [CLI](docs/cli.md) · [Solución de problemas](docs/problemas.md) · [Arquitectura](docs/architecture.md) · [Ruta de aprendizaje](learning-path/README.md) · [Validación](VALIDACION.md) · [Cambios](CHANGELOG.md) · [Plan](ROADMAP.md) · [Seguridad](SECURITY.md) · [Soporte](SUPPORT.md) · [Prompt maestro](PROMPT_MAESTRO.md)

## 📄 Licencia

[MIT](LICENSE).
