# 📡 Bot 02 · Health check con alerta

[← Tipos de bot](../README.md)

![Health check con alerta: cómo funciona](../../docs/assets/bot-02-monitoreo.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Te enteras de que el sitio está caído porque te llama un cliente. Este bot lo consulta cada minuto y emite un evento **solo cuando cambia el estado**: uno al caer y otro al volver. Si la caída dura tres horas, no recibes 180 alertas.

**Úsalo para**

- Sitios, APIs o servicios internos que responden por HTTP
- Encadenar una reacción a la caída: avisar, registrar, abrir un ticket

**No lo uses para**

- Métricas finas (CPU, latencia p99, gráficos): para eso está Prometheus o similar
- Vigilar el mismo equipo donde corre el bot: si se cae el equipo, se cae el bot

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Intervalo** | Es su activación natural | `monitor-web`: cada 60 segundos |
| **A mano** | Para comprobar ahora mismo | `ubf run monitor-web` |
| **Evento (los que emite)** | Activan a los bots que reaccionan | `service.down` lanza `alerta-caida`; `service.up` lanza `aviso-recuperacion` |

## 🔍 Cómo funciona

1. Hace un `GET` a la URL, sin seguir redirecciones.
2. Compara el código recibido con `expect_status`.
3. Compara ese resultado con el estado anterior, guardado en SQLite.
4. Si cambió de arriba a caído, emite `emit_down`; de caído a arriba, `emit_up`; si no cambió, calla.
5. Los bots que escuchan esos eventos se encolan solos.

## ⚙️ Configuración

```json
{"type":"http_check","url":"http://127.0.0.1:9123/","expect_status":200,"request_timeout":5,"emit_down":"service.down","emit_up":"service.up"}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `url` | obligatorio | `http` o `https`, sin credenciales |
| `expect_status` | `200` | Cualquier otro código cuenta como caído |
| `request_timeout` | `10` | Segundos, máximo 30 |
| `emit_down`, `emit_up` | sin evento | Tipo de evento a emitir |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

En una terminal, levanta un servicio de prueba:

```sh
python -m http.server 9123 --bind 127.0.0.1
```

En otra, consúltalo:

```sh
python -m ubf --root lab-data --config bots/02-monitoreo/bots.json run monitor-web
python -m ubf --root lab-data --config bots/02-monitoreo/bots.json work
```

1. Con el servicio arriba no se genera nada en `lab-data/artifacts/`.
2. Deténlo con Ctrl+C y repite los dos comandos: aparece `*-alerta-caida.json`.
3. Repite otra vez: **no** hay una segunda alerta.
4. Levántalo y repite: aparece `*-aviso-recuperacion.json`.

## 🏭 En producción

![Arquitectura de producción del bot 02: activación, motor, acción y resultado](../../docs/assets/prod-02.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/02-monitoreo/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable monitor-web` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Ponlo en un equipo distinto del que vigila, idealmente en otra red.
- Encadena `service.down` con el [notificador (10)](../10-notificador/README.md) para que el aviso llegue a un canal real.
- Alguien tiene que vigilar al vigilante: `Restart=always` en systemd como mínimo.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- La URL vigilada sale de la config, nunca de un evento.

**Prohibido**

- ⛔ Vigilar o sondear sistemas que no son tuyos o sin permiso.

## 🚧 Límites

- No sigue redirecciones: un 301 o 302 se evalúa como tal.
- Mide código de estado, no el contenido de la respuesta.
- Un solo resultado cambia el estado; no hay umbral de fallos consecutivos.
