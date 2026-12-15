# 💼 Bot 11 · Publicador en LinkedIn

[← Tipos de bot](../README.md)

![Publicador en LinkedIn: cómo funciona](../../docs/assets/bot-11-linkedin.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Uso responsable](#-uso-responsable) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Tienes el texto listo y quieres que salga en tu perfil desde un proceso tuyo, con registro de qué se publicó y cuándo. Este bot usa la **API oficial de LinkedIn** con el token de tu cuenta.

**Úsalo para**

- Publicar contenido tuyo, escrito o revisado por ti, en tu propio perfil
- Aprender cómo se integra una API con efectos públicos de forma segura

**No lo uses para**

- Spam, publicaciones en serie o cuentas que no son tuyas
- Enviar invitaciones o mensajes, reaccionar o extraer perfiles: no lo hace, y automatizar el sitio está prohibido por LinkedIn

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **A mano** | La recomendada: tú decides cuándo sale | `ubf run publicar-linkedin` |
| **Cron** | Programar una publicación ya revisada | `{"type":"cron","expr":"0 10 * * 2","timezone":"America/Santiago"}` |
| **Evento** | Después de una aprobación en otro sistema | `{"type":"event","event":"post.aprobado"}` |

## 🔍 Cómo funciona

1. Lee el texto desde `data/`. El contenido **nunca** sale del payload de un evento.
2. Con `dry_run: true` (por defecto) lo deja en `artifacts/` y termina.
3. Con `dry_run: false`, anota la intención en SQLite y comprueba dos cosas: que ese texto no se haya publicado antes y que no se haya pasado `max_per_day`.
4. Llama a `POST https://api.linkedin.com/rest/posts` y guarda el id que devuelve LinkedIn.
5. Si LinkedIn responde un 4xx, no se publicó y se puede reintentar. Si responde 5xx o no responde, **no se sabe**: el bot se detiene y te pide revisar tu perfil, para no publicar dos veces.

## ⚙️ Configuración

```json
{"type":"linkedin_post","name":"post","source":"post.txt",
 "author":"urn:li:person:TU_ID","api_version":"202611",
 "token_env":"UBF_LINKEDIN_TOKEN","max_per_day":1,"dry_run":true}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `source` | obligatorio | Archivo de texto en `<root>/data/`, hasta 3000 caracteres |
| `author` | obligatorio | Tu URN de persona: `urn:li:person:<id>` |
| `api_version` | obligatorio | Versión de la API en formato `YYYYMM`. LinkedIn retira cada versión al cabo de un tiempo |
| `token_env` | obligatorio | **Nombre** de la variable de entorno con tu token (scope `w_member_social`) |
| `max_per_day` | `1` | Tope por 24 horas. El máximo que acepta la config es 5 |
| `dry_run` | `true` | Hay que poner `false` de forma explícita para publicar |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

En simulación, sin cuenta ni token:

```sh
python -m ubf --root lab-data --config bots/11-linkedin/bots.json init
cp bots/11-linkedin/post.txt lab-data/data/
python -m ubf --root lab-data --config bots/11-linkedin/bots.json run publicar-linkedin
python -m ubf --root lab-data --config bots/11-linkedin/bots.json work
```

En `lab-data/artifacts/` queda el texto que se habría publicado.

Para publicar de verdad necesitas una app en [LinkedIn Developers](https://developer.linkedin.com/) con el producto *Share on LinkedIn*, tu token y tu URN. Luego: completa `author`, define `UBF_LINKEDIN_TOKEN` y cambia `dry_run` a `false`.

> El formato de la llamada sigue la [documentación oficial de la Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api) y está cubierto por tests con un servidor simulado. No se ha publicado nada en LinkedIn desde este repositorio.

## 🏭 En producción

![Arquitectura de producción del bot 11: activación, motor, acción y resultado](../../docs/assets/prod-11.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/11-linkedin/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable publicar-linkedin` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Deja la aprobación humana **antes** del bot: que alguien lea el texto y después emita `post.aprobado`.
- El token va en el archivo de entorno del servicio (`chmod 600`). Vence: anota cuándo renovarlo.
- Ten a mano el freno: `ubf disable publicar-linkedin` lo detiene sin tocar la config.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🛡️ Uso responsable

> [!WARNING]
> Este bot actúa hacia afuera y puede usarse mal. Antes de activarlo, lee la [guía de uso responsable](../../docs/uso-responsable.md).

- Publica solo contenido tuyo y en tu cuenta.
- Lee y cumple el [Acuerdo de usuario de LinkedIn](https://www.linkedin.com/legal/user-agreement) y los términos de su API.
- No subas los topes para publicar en serie. Una cuenta puede ser restringida o cerrada.

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- Autorización: OAuth con scope `w_member_social`. El token publica en tu nombre.
- Si se filtra, revoca el acceso de la app en la configuración de tu cuenta de LinkedIn.

**Prohibido**

- ⛔ Publicar en cuentas ajenas o falsas, o en serie.
- ⛔ Scraping, invitaciones o mensajes automatizados, y bots que manejan el sitio con clics.

## 🚧 Límites

- Solo texto, visibilidad pública, perfil personal. Sin imágenes ni páginas de empresa.
- No edita ni borra publicaciones.
