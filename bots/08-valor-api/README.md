# 📈 Bot 08 · Vigilante de un valor en una API

[← Tipos de bot](../README.md)

![Vigilante de un valor en una API: cómo funciona](../../docs/assets/bot-08-valor-api.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

"Avísame cuando el dólar pase de 1.000", "cuando queden menos de 10 unidades", "cuando la cola tenga más de 500 mensajes". Es el mismo problema: un número dentro de un JSON y un umbral. Este bot lo consulta y emite un evento **al cruzarlo**.

**Úsalo para**

- Precios, stock, tipos de cambio, tamaños de cola
- Cualquier API que responda JSON sin autenticación, o una interna

**No lo uses para**

- APIs que exigen token o login (todavía no envía headers propios)
- Señales que cambian en segundos

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Intervalo** | Su activación natural | `vigia-precio`: cada 900 segundos |
| **Cron** | Si el dato se publica a una hora fija | `{"type":"cron","expr":"15 9 * * 1-5"}` |
| **A mano** | Consultar ahora | `ubf run vigia-precio` |
| **Evento (los que emite)** | Uno al entrar y otro al salir | `precio.bajo` y `precio.normal` |

## 🔍 Cómo funciona

1. Hace un `GET` y lee hasta 1 MiB.
2. Busca el campo siguiendo `path`, con puntos: `items.0.precio` es el precio del primer elemento.
3. Aplica `op` contra `value`.
4. Compara con la vez anterior: si recién se cumple emite `emit_alert`; si deja de cumplirse, `emit_ok`.
5. Si la API no responde o el campo no está, la ejecución falla. Un error nunca se confunde con "todo normal".

## ⚙️ Configuración

```json
{"type":"json_watch","url":"http://127.0.0.1:9124/precio.json","path":"producto.precio",
 "op":"lt","value":500000,"emit_alert":"precio.bajo","emit_ok":"precio.normal"}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `url` | obligatorio | `http` o `https`, sin credenciales |
| `path` | obligatorio | Campo dentro del JSON, con puntos. Los números indexan listas |
| `op` | obligatorio | `lt` `lte` `gt` `gte` `eq` `ne` |
| `value` | obligatorio | Número; con `eq` y `ne` también texto o booleano |
| `request_timeout` | `10` | Segundos, máximo 30 |
| `emit_alert`, `emit_ok` | sin evento | Evento al entrar y al salir de la condición |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

En una terminal, levanta una API de mentira con el precio normal (649.990):

```sh
python -m http.server 9124 --bind 127.0.0.1 -d bots/08-valor-api/api
```

En otra:

```sh
python -m ubf --root lab-data --config bots/08-valor-api/bots.json run vigia-precio
python -m ubf --root lab-data --config bots/08-valor-api/bots.json work
```

No se genera nada. Ahora detén la API con Ctrl+C y levanta la de la oferta (479.990):

```sh
python -m http.server 9124 --bind 127.0.0.1 -d bots/08-valor-api/api-oferta
```

Repite `run` y `work`: aparece `*-oferta.json`. Repite otra vez: no hay un segundo aviso.

## 🏭 En producción

![Arquitectura de producción del bot 08: activación, motor, acción y resultado](../../docs/assets/prod-08.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/08-valor-api/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable vigia-precio` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Elige un intervalo razonable y revisa los términos de uso de la API: consultar cada segundo te puede bloquear.
- Configura `retry` para absorber cortes breves.
- Vigila la DLQ: el día que la API cambie de formato, lo vas a saber por ahí.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- La URL sale de la config y no se siguen redirecciones.

**Prohibido**

- ⛔ Saltarse la cuota o los términos de la API consultada.

## 🚧 Límites

- Sin headers ni autenticación personalizados.
- Una condición por acción. Sin histéresis: un valor que oscila sobre el umbral genera un evento en cada cruce.
