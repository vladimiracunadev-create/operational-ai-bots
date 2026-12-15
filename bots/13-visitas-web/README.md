# 🌐 Bot 13 · Visitador de páginas web

[← Tipos de bot](../README.md)

![Visitador de páginas web: cómo funciona](../../docs/assets/bot-13-visitas-web.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Uso responsable](#-uso-responsable) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Publicaste cambios y quieres saber cada mañana que la portada, la página de precios y la de contacto siguen abriendo. Este bot recorre una lista corta de páginas y deja un informe con el código, el tiempo y el título de cada una.

**Úsalo para**

- Revisión diaria de las páginas importantes de tu sitio
- Comprobar un sitio después de un despliegue

**No lo uses para**

- Inflar visitas o métricas: tiene tope de páginas, pausa obligatoria y se identifica como bot
- Extraer contenido de sitios ajenos (scraping)

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **Cron** | Su activación natural | `visitar-mi-sitio`: todos los días a las 07:00 de Santiago |
| **Evento** | Después de un despliegue | `{"type":"event","event":"deploy.listo"}` |
| **Webhook** | Tu CI avisa que terminó de publicar | `POST /api/events` con `"type":"deploy.listo"` |
| **A mano** | Revisar ahora | `ubf run visitar-mi-sitio` |

## 🔍 Cómo funciona

1. Por cada sitio, lee primero su `robots.txt`.
2. Si una página está prohibida, o el `robots.txt` no se puede leer, no la visita y lo anota.
3. Visita las demás de a una, esperando `delay_seconds` entre cada una, con el User-Agent `operational-ai-bots`.
4. Escribe una tabla con estado, tiempo de respuesta y `<title>`.

## ⚙️ Configuración

```json
{"type":"web_visit","name":"mi-sitio","delay_seconds":2,
 "urls":["https://misitio.example/","https://misitio.example/precios"]}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `name` | obligatorio | Parte del nombre del informe |
| `urls` | obligatorio | De 1 a 20 páginas, sin repetir |
| `delay_seconds` | `2` | Pausa entre visitas. Mínimo 1, máximo 60 |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

En una terminal, levanta un sitio de prueba:

```sh
python -m http.server 9125 --bind 127.0.0.1 -d bots/13-visitas-web/sitio
```

En otra:

```sh
python -m ubf --root lab-data --config bots/13-visitas-web/bots.json run visitar-mi-sitio
python -m ubf --root lab-data --config bots/13-visitas-web/bots.json work
```

El informe en `lab-data/artifacts/` muestra los tres casos:

| Página | Estado | Título |
|---|---|---|
| `/` | 200 | Inicio |
| `/precios.html` | 200 | Nuestros precios |
| `/no-existe.html` | 404 | |
| `/privado.html` | no visitada: robots.txt | |

## 🏭 En producción

![Arquitectura de producción del bot 13: activación, motor, acción y resultado](../../docs/assets/prod-13.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/13-visitas-web/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable visitar-mi-sitio` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Agrega el bot a tu analítica como tráfico excluido, para que no ensucie tus propias métricas.
- Para que tu CI lo active, el webhook va detrás de un proxy con TLS (ver [Producción](../../docs/produccion.md)).
- Para saber *al instante* que algo cayó usa el [monitoreo (02)](../02-monitoreo/README.md); este es para la revisión amplia.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🛡️ Uso responsable

> [!WARNING]
> Este bot actúa hacia afuera y puede usarse mal. Antes de activarlo, lee la [guía de uso responsable](../../docs/uso-responsable.md).

- Visita sitios tuyos o que tengas permiso de revisar.
- No bajes la pausa ni multipliques bots sobre el mismo sitio: eso se parece a un ataque.
- No lo uses para generar tráfico, impresiones o clics en publicidad: es fraude.

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- Se identifica con el User-Agent `operational-ai-bots` y obedece `robots.txt`.

**Prohibido**

- ⛔ Tráfico falso, fraude publicitario o clics automatizados.
- ⛔ Visitar de forma intensiva sitios ajenos: puede ser un ataque de denegación de servicio.

## 🚧 Límites

- No ejecuta JavaScript: ve lo que responde el servidor.
- No sigue redirecciones ni enlaces.
