# 🧰 Tipos de bot

[← README](../README.md)

> Para verlos correr sin configurar nada: `python3 -m ubf simular`.

Cada tipo vive en su carpeta, con su explicación, su configuración y un laboratorio para probarlo. El motor (cola, reintentos, auditoría) es común y está en [`ubf/`](../ubf).

### Operación

| # | Tipo | Qué hace | Se activa típicamente por |
|---|---|---|---|
| 01 | [⏱️ Jobs](01-jobs/README.md) | Tareas con horario, reintentos, timeout y DLQ | Cron |
| 02 | [📡 Monitoreo](02-monitoreo/README.md) | Avisa cuando una web cae y cuando vuelve | Intervalo |
| 04 | [💾 Backup](04-backup/README.md) | Comprime una carpeta y verifica cada archivo | Cron |
| 07 | [🗂️ Archivos](07-archivos/README.md) | Dice qué se agregó, modificó o borró en una carpeta | Intervalo |

### Datos

| # | Tipo | Qué hace | Se activa típicamente por |
|---|---|---|---|
| 03 | [🔄 ETL](03-etl/README.md) | Valida un CSV, lo carga a SQLite y reporta las filas malas | A mano o cron |
| 08 | [📈 Valor en una API](08-valor-api/README.md) | Avisa cuando un precio, stock o cifra cruza un umbral | Intervalo |
| 09 | [📊 Informes](09-informes/README.md) | Convierte una consulta SQL en un informe | Cron |

### Con IA

| # | Tipo | Qué hace | Se activa típicamente por |
|---|---|---|---|
| 05 | [🧠 IA por API](05-ia-api/README.md) | Clasifica tickets de texto libre con Claude | Evento o webhook |
| 06 | [🏠 IA local](06-ia-local/README.md) | Resume documentos con Ollama, sin que salgan de tu equipo | A mano o cron |

### Hacia afuera

Estos actúan sobre otros sistemas. Lee antes la [guía de uso responsable](../docs/uso-responsable.md) y [autorización y prohibiciones por red](../docs/redes.md).

| # | Tipo | Qué hace | Se activa típicamente por |
|---|---|---|---|
| 10 | [🔔 Notificador](10-notificador/README.md) | Manda un aviso a Slack, Discord u otro webhook | Evento |
| 11 | [💼 LinkedIn](11-linkedin/README.md) | Publica un texto tuyo por la API oficial | A mano |
| 12 | [🐘 Me gusta en Mastodon](12-me-gusta/README.md) | Marca las publicaciones que listaste, con tope diario | A mano |
| 13 | [🌐 Visitas web](13-visitas-web/README.md) | Revisa tus páginas y deja un informe, respetando `robots.txt` | Cron |
| 14 | [▶️ Me gusta en YouTube](14-youtube/README.md) | Me gusta a videos que elegiste, por la API oficial | **Solo** a mano |
| 15 | [💬 WhatsApp](15-whatsapp/README.md) | Aviso al teléfono con una plantilla aprobada por Meta | Evento o webhook |

Cada ficha explica qué resuelve, **qué lo activa**, cómo funciona, cómo probarlo y **cómo se pone en producción**, con su esquema. La guía común de despliegue está en [Producción](../docs/produccion.md).

Los laboratorios usan `lab-data/` como carpeta de trabajo, que Git ignora.

## Reglas comunes

- URLs, rutas, textos a publicar y claves salen **de la configuración o del entorno**, nunca del payload de un evento.
- Las rutas de origen son relativas a `<root>/data/` y no pueden salir de ahí.
- Los resultados se escriben en `<root>/artifacts/`. Ninguna acción borra ni modifica sus orígenes.
- La configuración es de confianza: quien puede editarla decide qué se lee y a qué URL se llama.

## Agregar un tipo nuevo

Crea `bots/NN-nombre/` con `README.md` y `bots.json`, agrega sus pruebas en `tests/`, su escenario en [`ubf/simulador.py`](../ubf/simulador.py) y súmalo a esta tabla. Un test falla si hay un bot sin escenario. El CI valida que cada `bots.json` cargue.
