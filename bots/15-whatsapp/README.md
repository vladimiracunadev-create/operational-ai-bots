# 💬 Bot 15 · Aviso por WhatsApp

[← Tipos de bot](../README.md)

![Aviso por WhatsApp: cómo funciona](../../docs/assets/bot-15-whatsapp.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Uso responsable](#-uso-responsable) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Hay avisos que nadie va a ver en un correo ni en un canal de Slack, pero sí en el teléfono. Este bot manda una **plantilla aprobada** por la WhatsApp Business Cloud API, la oficial de Meta, con datos tomados del evento.

**Úsalo para**

- Avisos operativos a ti o a tu equipo
- Notificaciones de un servicio a personas que aceptaron recibirlas

**No lo uses para**

- Difusiones o campañas a listas de números
- Escribirle a quien no dio su consentimiento
- Automatizar WhatsApp Web o tu número personal: no es la API oficial y pueden bloquearte el número

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Evento** | Su activación natural | `aviso-whatsapp`: cuando ocurre `pedido.atrasado` |
| **Webhook** | El evento viene de otro sistema | `POST /api/events` con `"type":"pedido.atrasado"` |
| **Cadena** | Otro bot detecta y este avisa | Cambia el evento a `service.down` para enterarte de una caída del [bot 02](../02-monitoreo/README.md) |

## 🔍 Cómo funciona

1. Toma del evento los campos de `fields`, en orden: el primero llena `{{1}}` en la plantilla, el segundo `{{2}}`, y así.
2. Con `dry_run: true` (por defecto) guarda el mensaje en `artifacts/`, sin número de teléfono, y termina.
3. Con `dry_run: false`, lee el token y el número de destino desde variables de entorno.
4. Revisa el tope diario y que ese aviso no se haya enviado ya.
5. Llama a `POST graph.facebook.com/v27.0/<id>/messages`. Una respuesta correcta significa que Meta **aceptó** el mensaje, no que llegó.

## ⚙️ Configuración

```json
{"type":"whatsapp_notify","name":"aviso-whatsapp","phone_number_id":"000000000000000",
 "token_env":"UBF_WHATSAPP_TOKEN","to_env":"UBF_WHATSAPP_TO",
 "template":"pedido_atrasado","language":"es",
 "fields":["pedido","cliente","dias"],"max_per_day":20,"dry_run":true}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `phone_number_id` | obligatorio | El ID de **tu** número de WhatsApp Business en Meta |
| `token_env` | obligatorio | **Nombre** de la variable con tu token de acceso |
| `to_env` | obligatorio | **Nombre** de la variable con el número de destino, con `+` y código de país. Así el teléfono no queda en Git |
| `template`, `language` | obligatorio | Nombre e idioma de una plantilla en estado `APPROVED` |
| `fields` | ninguno | Campos del evento que llenan la plantilla, en orden |
| `api_version` | `v27.0` | Versión de la Graph API |
| `max_per_day` | `20` | Tope por 24 horas. El máximo que acepta la config es 100 |
| `dry_run` | `true` | Hay que poner `false` de forma explícita |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

En simulación, sin cuenta de Meta:

```sh
python -m ubf --root lab-data --config bots/15-whatsapp/bots.json emit pedido.atrasado --payload '{"pedido":"A-1042","cliente":"Ferretería Sur","dias":3}'
python -m ubf --root lab-data --config bots/15-whatsapp/bots.json work
```

En `lab-data/artifacts/` queda el JSON exacto de la plantilla con sus valores.

> El formato sigue la documentación oficial de la Cloud API y está cubierto por tests con un servidor simulado. No se ha enviado ningún mensaje real desde este repositorio.

## 🏭 En producción

![Arquitectura de producción del bot 15: activación, motor, acción y resultado](../../docs/assets/prod-15.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/15-whatsapp/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable aviso-whatsapp` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Necesitas: cuenta de Meta Business, un número para la API y la plantilla aprobada. Créala primero, la revisión es de Meta.
- Cada mensaje entregado puede tener costo. Ver [costos y canales](../../docs/costos-y-canales.md).
- Resérvalo para lo urgente y manda el resto a Slack con el [bot 10](../10-notificador/README.md): la gente silencia un número que le escribe por todo.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🛡️ Uso responsable

> [!WARNING]
> Este bot actúa hacia afuera y puede usarse mal. Antes de activarlo, lee la [guía de uso responsable](../../docs/uso-responsable.md).

- Escribe solo a quien aceptó recibir tus mensajes, y deja una forma simple de dejar de recibirlos.
- El número de teléfono es un dato personal.
- No subas el tope para hacer difusión: Meta puede pausar tu plantilla o bloquear el número.

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- Autorización: token de Meta con permiso para enviar desde tu número. Se revoca en Meta Business.
- El número de destino vive en una variable de entorno y no se guarda en la base ni en los archivos de simulación.

**Prohibido**

- ⛔ Escribir sin consentimiento de quien recibe.
- ⛔ Difusión masiva o campañas con este bot.
- ⛔ Automatizar WhatsApp Web o usar librerías no oficiales.

## 🚧 Límites

- Un destinatario por acción, solo plantillas con parámetros de texto en el cuerpo.
- No recibe respuestas ni confirma la entrega.
