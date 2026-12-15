# ⏱️ Bot 01 · Jobs programados y por eventos

[← Tipos de bot](../README.md)

![Jobs programados y por eventos: cómo funciona](../../docs/assets/bot-01-jobs.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Toda empresa tiene tareas del tipo "cada día a las 9 hay que hacer esto" o "cuando pase X, haz Y". Suelen terminar en la memoria de una persona o en un script suelto que falla en silencio. Este bot les da horario, reintentos, límite de tiempo y un registro de qué pasó.

**Úsalo para**

- Tareas que se repiten con un calendario claro
- Procesos que a veces fallan y conviene reintentar
- Cualquier cosa de la que después te van a preguntar "¿corrió anoche?"

**No lo uses para**

- Tareas que deben reaccionar en milisegundos
- Procesos que necesitan criterio en cada paso: eso es trabajo de un agente

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Cron** | Corre a una hora del calendario | `informe-habil`: `0 9 * * 1-5`, días hábiles a las 09:00 |
| **Intervalo** | Corre cada N segundos | `{"type":"interval","seconds":300}` |
| **Evento** | Corre cuando otro bot o sistema emite un evento | `{"type":"event","event":"pedido.creado"}` |
| **A mano** | Lo lanzas tú | `ubf run tarea-lenta` |

## 🔍 Cómo funciona

1. El disparador registra un evento y encola una ejecución en SQLite.
2. El worker toma la ejecución con un *lease*, para que ningún otro worker la tome.
3. Ejecuta las acciones en orden y guarda un checkpoint después de cada una.
4. Si algo falla, espera según el backoff y reintenta desde el último checkpoint.
5. Si se agotan los intentos, la ejecución queda en la DLQ hasta que alguien decida.

## ⚙️ Configuración

El archivo [`bots.json`](bots.json) trae tres bots, cada uno para mostrar una cosa:

| Bot | Muestra |
|---|---|
| `informe-habil` | Cron con zona horaria y `misfire: skip`: si el equipo estaba apagado a esa hora, no corre tarde |
| `tarea-lenta` | Una ejecución de 30 segundos que se puede cancelar a mitad |
| `tarea-con-limite` | `timeout_seconds: 3` sobre una tarea de 30: falla, reintenta con backoff y acaba en la DLQ |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

```sh
python -m ubf --root lab-data --config bots/01-jobs/bots.json run tarea-con-limite
python -m ubf --root lab-data --config bots/01-jobs/bots.json work
```

Repite `work` dejando unos segundos entre cada vez. Al tercer intento fallido, la ejecución aparece aquí:

```sh
python -m ubf --root lab-data --config bots/01-jobs/bots.json dlq list
```

Para probar la cancelación, lanza `tarea-lenta`, ejecuta `work` y desde otra terminal usa `status` para ver su `id` y `cancel ID_EJECUCION`.

## 🏭 En producción

![Arquitectura de producción del bot 01: activación, motor, acción y resultado](../../docs/assets/prod-01.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/01-jobs/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable tarea-con-limite` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Un solo servicio `daemon` atiende todos los horarios. No necesitas una línea de crontab por tarea.
- Pon `timeout_seconds` en todos los bots: el worker es secuencial y una tarea colgada atrasa a las demás.
- Decide `misfire` por tarea: `skip` para "el informe de las 9", `fire_once` para "el cierre tiene que ocurrir sí o sí".

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- La config decide qué corre: solo tú debes poder editarla.

**Prohibido**

- ⛔ Correr el servicio como root.

## 🚧 Límites

- Solo corre mientras `daemon`, `serve` o `work` estén activos.
- Timeout y cancelación son cooperativos: se revisan entre acciones y durante `wait`.
