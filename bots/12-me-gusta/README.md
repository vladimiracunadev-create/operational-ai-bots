# 👍 Bot 12 · Me gusta en Mastodon

[← Tipos de bot](../README.md)

![Me gusta en Mastodon: cómo funciona](../../docs/assets/bot-12-me-gusta.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Uso responsable](#-uso-responsable) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Quieres ver cómo funciona un bot que pulsa "me gusta" sin caer en una granja de interacciones. Este marca como favoritas, con tu cuenta y por la **API oficial de Mastodon**, las publicaciones que tú pusiste en una lista. Para hacer lo mismo en YouTube está el [bot 14](../14-youtube/README.md).

**Úsalo para**

- Apoyar publicaciones concretas que ya leíste y elegiste
- Aprender topes, idempotencia y simulación en una acción social

**No lo uses para**

- Inflar métricas, hacer *engagement farming* o intercambios de likes
- Dar me gusta por palabra clave o por hashtag: a propósito, no lo implementa

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **A mano** | La recomendada: actualizas la lista y lo lanzas | `ubf run me-gusta` |
| **Cron** | Procesar una vez al día la lista que fuiste armando | `{"type":"cron","expr":"0 20 * * *"}` |
| **Evento** | Después de que apruebes la lista en otro sistema | `{"type":"event","event":"lista.aprobada"}` |

## 🔍 Cómo funciona

1. Lee los IDs desde la config. Un evento puede activar el bot, pero **no puede decirle qué marcar**.
2. Con `dry_run: true` (por defecto) escribe las llamadas que haría y termina.
3. Con `dry_run: false`, por cada ID revisa en SQLite si ya lo marcó y si queda cupo en `max_per_day`.
4. Llama a `POST /api/v1/statuses/:id/favourite` en tu instancia.
5. Si falla a mitad, al reintentar sigue con los que faltan.

## ⚙️ Configuración

```json
{"type":"mastodon_like","name":"me-gusta","instance":"https://mastodon.social",
 "token_env":"UBF_MASTODON_TOKEN","status_ids":["111111111111111111"],
 "max_per_day":10,"dry_run":true}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `instance` | obligatorio | Tu servidor de Mastodon, con `https` |
| `status_ids` | obligatorio | De 1 a 20 IDs de publicaciones, como texto. El ID es el número al final de su URL en tu instancia |
| `token_env` | obligatorio | **Nombre** de la variable con tu token. Basta el scope `write:favourites` |
| `max_per_day` | `10` | Tope por 24 horas. El máximo que acepta la config es 30 |
| `dry_run` | `true` | Hay que poner `false` de forma explícita |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

En simulación, sin cuenta ni token:

```sh
python -m ubf --root lab-data --config bots/12-me-gusta/bots.json run me-gusta
python -m ubf --root lab-data --config bots/12-me-gusta/bots.json work
```

En `lab-data/artifacts/` quedan las llamadas que habría hecho.

Para usarlo de verdad: en tu instancia, *Preferencias → Desarrollo → Nueva aplicación* con scope `write:favourites`, define `UBF_MASTODON_TOKEN`, pon IDs reales y cambia `dry_run` a `false`.

> Cubierto por tests con un servidor simulado. No se ha ejecutado contra una instancia real desde este repositorio.

## 🏭 En producción

![Arquitectura de producción del bot 12: activación, motor, acción y resultado](../../docs/assets/prod-12.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/12-me-gusta/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable me-gusta` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Crea un token **solo** con `write:favourites`: si se filtra, no sirve para publicar ni leer tus mensajes.
- Lee las reglas de tu instancia: varias exigen marcar las cuentas automatizadas como bot.
- Mantén el tope bajo. El freno es `ubf disable me-gusta`.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🛡️ Uso responsable

> [!WARNING]
> Este bot actúa hacia afuera y puede usarse mal. Antes de activarlo, lee la [guía de uso responsable](../../docs/uso-responsable.md).

- Marca solo lo que de verdad elegiste.
- No lo uses con varias cuentas ni para mover métricas: es manipulación de la plataforma.
- Si la red social no ofrece una API para esta acción, no la automatices simulando clics.

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- Autorización: token de tu instancia con scope `write:favourites` y nada más.
- Se revoca en *Preferencias → Desarrollo*.

**Prohibido**

- ⛔ Inflar métricas, granjas de favoritos o varias cuentas coordinadas.
- ⛔ Saltarse las reglas de tu instancia.

## 🚧 Límites

- Solo Mastodon. No quita favoritos.
- No busca ni selecciona publicaciones.
