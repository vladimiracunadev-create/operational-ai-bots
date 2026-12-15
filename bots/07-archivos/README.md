# 🗂️ Bot 07 · Vigilante de archivos

[← Tipos de bot](../README.md)

![Vigilante de archivos: cómo funciona](../../docs/assets/bot-07-archivos.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Una carpeta compartida con contratos, listas de precios o configuraciones, y un día un monto es distinto y nadie sabe desde cuándo. Este bot saca la huella de cada archivo y emite un evento diciendo **qué se agregó, qué se modificó y qué se borró**.

**Úsalo para**

- Detectar cambios en carpetas importantes
- Disparar un proceso cuando llega un documento

**No lo uses para**

- Vigilar en tiempo real: revisa cada cierto intervalo
- Saber *quién* lo cambió o qué línea: compara huellas, no autores ni contenido

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Intervalo** | Su activación natural | `vigia-contratos`: cada 300 segundos |
| **Cron** | Una revisión al cierre del día | `{"type":"cron","expr":"0 19 * * 1-5"}` |
| **A mano** | Revisar ahora | `ubf run vigia-contratos` |
| **Evento (el que emite)** | Activa lo que quieras después | `contratos.cambiaron` lanza `registro-cambios` |

## 🔍 Cómo funciona

1. Recorre la carpeta y calcula el SHA-256 de cada archivo, sin seguir enlaces simbólicos.
2. Compara con la foto guardada en SQLite la vez anterior.
3. La primera vez solo guarda la línea base.
4. Si hay diferencias, emite el evento con las cantidades y los nombres, y guarda la foto nueva en la misma transacción.

## ⚙️ Configuración

```json
{"type":"file_watch","source":"contratos","emit":"contratos.cambiaron"}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `source` | obligatorio | Carpeta relativa a `<root>/data/`, hasta 10.000 archivos |
| `emit` | sin evento | Payload: `added`, `modified`, `removed` y hasta 40 nombres en `added_files`, `modified_files`, `removed_files` |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

```sh
python -m ubf --root lab-data --config bots/07-archivos/bots.json init
cp -r bots/07-archivos/contratos lab-data/data/
python -m ubf --root lab-data --config bots/07-archivos/bots.json run vigia-contratos
python -m ubf --root lab-data --config bots/07-archivos/bots.json work
```

Esa fue la línea base. Ahora cambia un contrato y vuelve a pasar:

```sh
echo "Monto: 520000" >> lab-data/data/contratos/arriendo.txt
```

```sh
python -m ubf --root lab-data --config bots/07-archivos/bots.json run vigia-contratos
python -m ubf --root lab-data --config bots/07-archivos/bots.json work
```

En `lab-data/artifacts/` aparece `*-cambios-en-contratos.json` con `"modified_files": ["arriendo.txt"]`.

## 🏭 En producción

![Arquitectura de producción del bot 07: activación, motor, acción y resultado](../../docs/assets/prod-07.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/07-archivos/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable vigia-contratos` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Corre el servicio con un usuario que tenga permiso de **solo lectura** sobre la carpeta vigilada.
- Ajusta el intervalo al tamaño: cada pasada lee todos los archivos.
- Encadena el evento con el [notificador (10)](../10-notificador/README.md) si quieres enterarte en un chat.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- Los nombres de archivo quedan en la auditoría: pueden revelar información.

**Prohibido**

- ⛔ Usarlo para vigilar a personas (carpetas personales de empleados, por ejemplo) sin que lo sepan y sin base legal.

## 🚧 Límites

- Un cambio que se hace y se deshace entre dos pasadas no se ve.
- Un archivo renombrado aparece como uno borrado y uno agregado.
