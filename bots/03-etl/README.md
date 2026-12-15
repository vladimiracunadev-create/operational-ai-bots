# 🔄 Bot 03 · CSV a SQLite con validación

[← Tipos de bot](../README.md)

![CSV a SQLite con validación: cómo funciona](../../docs/assets/bot-03-etl.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Alguien te manda una planilla exportada y una celda dice "muchos" donde debía ir un número. O la carga entera revienta, o el dato malo entra y lo descubres en el informe. Este bot valida fila por fila: carga las buenas y te dice en qué línea están las malas.

**Úsalo para**

- Exportaciones periódicas en CSV que hay que dejar consultables
- Recibir datos de terceros en los que no confías del todo

**No lo uses para**

- Volúmenes de muchos gigabytes o cargas incrementales
- Transformaciones complejas entre varias tablas

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **A mano** | Cuando llega una planilla | `ubf run etl-ventas` |
| **Cron** | Si el CSV se deja cada noche en la misma ruta | `{"type":"cron","expr":"30 2 * * *"}` |
| **Evento** | Cuando otro proceso avisa que el CSV está listo | `{"type":"event","event":"export.listo"}` |
| **Webhook** | Cuando ese aviso viene de otro sistema | `POST /api/events` con ese tipo de evento |

## 🔍 Cómo funciona

1. Abre el CSV desde `data/` y comprueba que estén todas las columnas declaradas.
2. Convierte cada valor al tipo declarado: `text`, `int` o `float`.
3. Las filas que convierten se insertan en una base temporal; las que no, se anotan con su número de línea.
4. Solo al terminar, la base temporal se renombra a su nombre final. Si falla antes, no queda nada a medias.

## ⚙️ Configuración

```json
{"type":"csv_to_sqlite","name":"ventas","source":"ventas.csv","table":"ventas","columns":{"producto":"text","cantidad":"int","precio":"float"}}
```

| Campo | Notas |
|---|---|
| `name` | Parte del nombre del archivo resultante |
| `source` | Ruta relativa a `<root>/data/` |
| `table` | Nombre de la tabla a crear |
| `columns` | Columna → `text`, `int` o `float`. Todas son obligatorias; las columnas extra del CSV se ignoran |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

```sh
python -m ubf --root lab-data --config bots/03-etl/bots.json init
cp bots/03-etl/ventas.csv lab-data/data/
python -m ubf --root lab-data --config bots/03-etl/bots.json run etl-ventas
python -m ubf --root lab-data --config bots/03-etl/bots.json work
```

El CSV de ejemplo tiene cuatro filas y una mala a propósito (`té,muchos,900`). En `lab-data/artifacts/` queda un `.sqlite` con tres filas. Con `trace` y el `event_id` que imprimió `run`, verás `loaded: 3`, `rejected: 1` y la línea del error.

## 🏭 En producción

![Arquitectura de producción del bot 03: activación, motor, acción y resultado](../../docs/assets/prod-03.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/03-etl/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable etl-ventas` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- El sistema de origen deja el CSV en `<root>/data/` **renombrándolo al final** (escribir `ventas.tmp` y luego `mv`), para que el bot nunca lea uno a medio escribir.
- Que una ejecución termine bien no significa que todas las filas entraron: revisa `rejected` en la traza.
- Cada ejecución deja una base nueva. Programa la limpieza de `artifacts/`.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- El CSV es entrada no confiable: se valida por tipo y nunca se ejecuta.

**Prohibido**

- ⛔ Cargar datos personales que no tienes derecho a tratar.

## 🚧 Límites

- Un valor vacío invalida la fila. No hay columnas opcionales ni fechas.
- Separador coma. Se guardan las primeras 20 descripciones de error.
- Cada ejecución crea su propia base; no hace cargas incrementales.
