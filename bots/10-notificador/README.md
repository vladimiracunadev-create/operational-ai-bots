# 🔔 Bot 10 · Notificador por webhook

[← Tipos de bot](../README.md)

![Notificador por webhook: cómo funciona](../../docs/assets/bot-10-notificador.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Los otros bots detectan cosas; este es el que **te lo dice**. Toma un evento, arma un mensaje con una plantilla y lo envía a un webhook entrante: Slack, Discord, Mattermost o un sistema tuyo.

**Úsalo para**

- Llevar alertas de cualquier otro bot a un canal donde alguien las lea
- Avisos automáticos ante eventos de tu negocio

**No lo uses para**

- Envíos masivos a clientes o campañas
- Mensajes que no pueden duplicarse bajo ninguna circunstancia (ver límites)

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Evento** | Su activación natural | `avisar-equipo`: cuando ocurre `pedido.atrasado` |
| **Webhook** | El evento viene de otro sistema | `POST /api/events` con `"type":"pedido.atrasado"` |
| **Archivo** | Un proceso deja un JSON en `inbox/` | Con un disparador sobre `file.received` |

## 🔍 Cómo funciona

1. Recibe el evento con sus datos.
2. Reemplaza cada `{campo}` de `message` por el valor de ese campo en el evento. Si no existe, lo deja tal cual.
3. Con `dry_run: true`, escribe el mensaje en `artifacts/` y termina.
4. Con `dry_run: false`, lee la URL desde la variable de entorno `url_env` y hace un `POST` con `{field: mensaje}`.
5. Si falla, reintenta. La URL nunca aparece en los errores ni en la auditoría, porque en un webhook la URL es el secreto.

## ⚙️ Configuración

```json
{"type":"notify","name":"aviso","url_env":"UBF_WEBHOOK_URL","field":"text",
 "message":"El pedido {pedido} de {cliente} lleva {dias} días de atraso.","dry_run":true}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `url_env` | obligatorio | **Nombre** de la variable de entorno con la URL. Debe empezar con `UBF_` |
| `message` | obligatorio | Plantilla con `{campos}` del evento |
| `field` | `text` | Clave del JSON enviado. Slack usa `text`; Discord, `content` |
| `dry_run` | `true` | Hay que poner `false` de forma explícita para enviar |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

No necesita ninguna cuenta: viene en simulación.

```sh
python -m ubf --root lab-data --config bots/10-notificador/bots.json emit pedido.atrasado --payload '{"pedido":"A-1042","cliente":"Ferretería Sur","dias":3}'
python -m ubf --root lab-data --config bots/10-notificador/bots.json work
```

En `lab-data/artifacts/` queda el mensaje exacto que se habría enviado:

```json
{"text": "El pedido A-1042 de Ferretería Sur lleva 3 días de atraso."}
```

## 🏭 En producción

![Arquitectura de producción del bot 10: activación, motor, acción y resultado](../../docs/assets/prod-10.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/10-notificador/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable avisar-equipo` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Revisa primero los mensajes en `dry_run` unos días. Después cambia a `false`.
- Manda al principio a un canal de pruebas.
- Si el evento lo manda otro sistema, haz que envíe un `id` estable: el mismo `id` dos veces produce **un** aviso.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- Autorización: un *incoming webhook* creado en Slack o Discord. **La URL es la credencial**: quien la tenga puede escribir en tu canal.
- Si se filtra, elimina ese webhook en la plataforma y crea otro.

**Prohibido**

- ⛔ Spam o mensajes masivos.
- ⛔ Poner claves o datos personales dentro del mensaje.
- ⛔ Publicar la URL en Git, en un issue o en una captura.

## 🚧 Límites

- Entrega *al menos una vez*: si el proceso muere justo entre enviar y guardar el checkpoint, el mensaje puede repetirse.
- Solo `POST` JSON con un campo. Sin adjuntos ni correo.
