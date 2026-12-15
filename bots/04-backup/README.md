# 💾 Bot 04 · Backup verificado

[← Tipos de bot](../README.md)

![Backup verificado: cómo funciona](../../docs/assets/bot-04-backup.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Un respaldo que nunca se probó es una suposición. Este bot comprime una carpeta, **vuelve a leer el ZIP y compara el SHA-256 de cada archivo** antes de darlo por bueno.

**Úsalo para**

- Carpetas de documentos, configuraciones o exportaciones de tamaño moderado
- Tener una copia diaria con constancia de que se hizo

**No lo uses para**

- Bases de datos en uso: expórtalas primero
- Ser tu única copia: un ZIP en el mismo disco no te salva de perder el disco

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Cron** | Su activación natural | `backup-documentos`: todos los días a las 03:00 de Santiago |
| **A mano** | Antes de un cambio riesgoso | `ubf run backup-documentos` |
| **Evento** | Antes o después de otro proceso | `{"type":"event","event":"deploy.pendiente"}` |

## 🔍 Cómo funciona

1. Recorre la carpeta sin seguir enlaces simbólicos.
2. Comprime a un ZIP temporal calculando el SHA-256 de cada archivo mientras lo lee.
3. Cierra el ZIP, lo abre de nuevo y recalcula cada huella.
4. Si todas coinciden, lo renombra a su nombre final. Si no, o si cancelas, borra el temporal.

## ⚙️ Configuración

```json
{"type":"backup","name":"documentos","source":"documentos"}
```

| Campo | Notas |
|---|---|
| `source` | Carpeta relativa a `<root>/data/` |
| `name` | Parte del nombre del ZIP en `<root>/artifacts/` |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

```sh
python -m ubf --root lab-data --config bots/04-backup/bots.json init
mkdir lab-data/data/documentos
echo "contenido importante" > lab-data/data/documentos/notas.txt
python -m ubf --root lab-data --config bots/04-backup/bots.json run backup-documentos
python -m ubf --root lab-data --config bots/04-backup/bots.json work
```

En `lab-data/artifacts/` aparece un `.zip`. El resultado de la acción (visible con `trace`) incluye `verified: true`, la cantidad de archivos y la huella del ZIP.

## 🏭 En producción

![Arquitectura de producción del bot 04: activación, motor, acción y resultado](../../docs/assets/prod-04.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/04-backup/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable backup-documentos` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Saca el ZIP de la máquina con otra herramienta (`rsync`, `rclone`). Este bot no lo copia afuera.
- Define la retención: el bot **no borra respaldos antiguos**.
- Una vez al mes, descomprime uno en una carpeta aparte y ábrelo.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- El ZIP no va cifrado y contiene todo lo que había en la carpeta, incluidas claves si las hubiera.

**Prohibido**

- ⛔ Dejar respaldos en carpetas públicas o sincronizadas con terceros sin cifrar.

## 🚧 Límites

- No borra backups antiguos ni cifra.
- No sigue enlaces simbólicos (se cuentan en `skipped`) ni guarda carpetas vacías.
- No congela los archivos: si cambian mientras se leen, se guarda lo que se alcanzó a leer.
