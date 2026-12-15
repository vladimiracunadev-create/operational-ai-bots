# 📊 Bot 09 · Informes desde SQLite

[← Tipos de bot](../README.md)

![Informes desde SQLite: cómo funciona](../../docs/assets/bot-09-informes.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Cada lunes alguien abre la base, corre la misma consulta y pega el resultado en un correo. Este bot guarda la consulta en la config y deja el informe listo a las 8:00, sin posibilidad de modificar los datos.

**Úsalo para**

- Informes periódicos que salen de una consulta
- Dejar un resumen de lo que cargó el [bot ETL (03)](../03-etl/README.md)

**No lo uses para**

- Dashboards interactivos
- Bases que no sean SQLite

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Cron** | Su activación natural | `informe-ventas`: lunes a las 08:00 de Santiago |
| **Evento** | Apenas termina otro proceso | `{"type":"event","event":"cierre.listo"}` |
| **A mano** | Lo quiero ahora | `ubf run informe-ventas` |

## 🔍 Cómo funciona

1. Abre la base de `data/` con `mode=ro`, es decir, solo lectura.
2. Instala un autorizador de SQLite que solo permite leer: escribir, borrar o adjuntar otra base se rechaza.
3. Ejecuta la `query` de la config y toma hasta `max_rows` filas.
4. Escribe una tabla Markdown en `artifacts/`, con reemplazo atómico.

## ⚙️ Configuración

```json
{"type":"sqlite_report","name":"ventas-por-sucursal","source":"ventas.sqlite",
 "title":"Ventas por sucursal",
 "query":"SELECT sucursal, count(*) AS ventas, sum(monto) AS total FROM ventas GROUP BY sucursal ORDER BY total DESC"}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `name` | obligatorio | Parte del nombre del archivo |
| `source` | obligatorio | Base SQLite relativa a `<root>/data/` |
| `query` | obligatorio | Una sola sentencia `SELECT` |
| `title` | el `name` | Título del informe |
| `max_rows` | `500` | De 1 a 10.000 |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

```sh
python -m ubf --root lab-data --config bots/09-informes/bots.json init
cp bots/09-informes/ventas.sqlite lab-data/data/
python -m ubf --root lab-data --config bots/09-informes/bots.json run informe-ventas
python -m ubf --root lab-data --config bots/09-informes/bots.json work
```

En `lab-data/artifacts/` queda esto:

| sucursal | ventas | total |
|---|---|---|
| Santiago | 3 | 261000 |
| Concepción | 1 | 102000 |
| Valparaíso | 2 | 95000 |

## 🏭 En producción

![Arquitectura de producción del bot 09: activación, motor, acción y resultado](../../docs/assets/prod-09.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/09-informes/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable informe-ventas` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Apunta a una **copia** de la base productiva, no a la base que usa tu aplicación: una consulta larga puede estorbarle.
- Pon `timeout_seconds`: una consulta mal escrita puede no terminar.
- El informe contiene datos del negocio. Los permisos de `artifacts/` importan.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- La base se abre en solo lectura y con un autorizador que rechaza escrituras.
- El informe hereda la sensibilidad de los datos.

**Prohibido**

- ⛔ Sacar informes con datos personales hacia quien no debe verlos.

## 🚧 Límites

- Solo SQLite. Sin parámetros en la consulta.
- Genera el archivo; no lo envía por correo.
