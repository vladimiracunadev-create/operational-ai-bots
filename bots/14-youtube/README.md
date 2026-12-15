# ▶️ Bot 14 · Me gusta en YouTube

[← Tipos de bot](../README.md)

![Me gusta en YouTube: cómo funciona](../../docs/assets/bot-14-youtube.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Uso responsable](#-uso-responsable) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Juntaste una lista de videos que viste y quieres dejarles me gusta de una vez, con tu cuenta. Este bot lo hace por la **YouTube Data API v3** oficial. Según la propia documentación de Google, esto registra tu valoración y actualiza tu lista de videos que te gustan; **no cambia el contador público del video**.

**Úsalo para**

- Dejar me gusta a videos que viste y elegiste, en tu cuenta
- Aprender un flujo OAuth real con token de refresco

**No lo uses para**

- Inflar videos, propios o ajenos
- Automatizarlo por horario o por evento: las políticas de YouTube lo prohíben y el motor rechaza esa config

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **A mano** | La **única** permitida | `ubf run me-gusta-youtube` |
| **Cron, intervalo o evento** | Rechazados | El motor no carga la config: `youtube_like solo admite disparador manual` |

## 🔍 Cómo funciona

1. Lee los IDs desde la config.
2. Con `dry_run: true` (por defecto) escribe las llamadas que haría y termina.
3. Con `dry_run: false`, cambia tu token de refresco por un token de acceso temporal en Google.
4. Por cada video revisa si ya lo marcó y si queda cupo, y llama a `POST videos/rate?rating=like`.
5. Los tokens no se guardan en la base ni aparecen en la auditoría.

## ⚙️ Configuración

```json
{"type":"youtube_like","name":"me-gusta-youtube",
 "client_id_env":"UBF_YOUTUBE_CLIENT_ID","client_secret_env":"UBF_YOUTUBE_CLIENT_SECRET",
 "refresh_token_env":"UBF_YOUTUBE_REFRESH_TOKEN",
 "video_ids":["VIDEO_ID_01"],"max_per_day":10,"dry_run":true}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `video_ids` | obligatorio | De 1 a 20. Son los 11 caracteres que van después de `watch?v=` |
| `client_id_env`, `client_secret_env` | obligatorio | **Nombres** de las variables con las credenciales OAuth de tu proyecto en Google Cloud |
| `refresh_token_env` | obligatorio | **Nombre** de la variable con tu token de refresco (scope `youtube.force-ssl`) |
| `max_per_day` | `10` | Tope por 24 horas. El máximo que acepta la config es 30 |
| `dry_run` | `true` | Hay que poner `false` de forma explícita |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

En simulación, sin cuenta ni claves:

```sh
python -m ubf --root lab-data --config bots/14-youtube/bots.json run me-gusta-youtube
python -m ubf --root lab-data --config bots/14-youtube/bots.json work
```

En `lab-data/artifacts/` quedan las llamadas que habría hecho.

> Cubierto por tests con respuestas simuladas. No se ha ejecutado contra YouTube desde este repositorio.

## 🏭 En producción

![Arquitectura de producción del bot 14: activación, motor, acción y resultado](../../docs/assets/prod-14.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/14-youtube/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable me-gusta-youtube` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Este bot **no va en un horario**. En producción significa: instalado en tu equipo o servidor, y lo lanzas tú.
- Cada llamada gasta 50 unidades de la cuota diaria de tu proyecto. Ver [costos](../../docs/costos-y-canales.md).
- Si Google deja de renovar el token, hay que autorizar la app de nuevo.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🛡️ Uso responsable

> [!WARNING]
> Este bot actúa hacia afuera y puede usarse mal. Antes de activarlo, lee la [guía de uso responsable](../../docs/uso-responsable.md).

- Marca solo videos que viste y elegiste.
- Nada de intercambios de likes, recompensas por interactuar ni cuentas múltiples.
- Lee las [políticas para desarrolladores de YouTube](https://developers.google.com/youtube/terms/developer-policies).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- Autorización: OAuth de Google con scope `youtube.force-ssl`, que permite bastante más que dar me gusta. Protege el token de refresco como una contraseña.
- Se revoca en [myaccount.google.com/permissions](https://myaccount.google.com/permissions).

**Prohibido**

- ⛔ Automatizar me gusta por horario o por evento.
- ⛔ Intercambios de likes, incentivos por interactuar o inflar videos.

## 🚧 Límites

- Solo da me gusta. No comenta, no se suscribe, no quita valoraciones.
- La autorización OAuth inicial la haces tú, fuera del bot.
