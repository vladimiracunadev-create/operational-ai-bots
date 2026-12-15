# 🌐 Redes y canales: autorización, seguridad y prohibiciones

[← Índice](README.md)

Antes de conectar un bot a una cuenta real hay que poder contestar cuatro cosas: **quién lo autoriza, qué puede hacer con ese permiso, qué está prohibido y cómo se corta**. Esta página lo resume para cada servicio con el que habla este repositorio.

## De un vistazo

| Servicio | Bot | Cómo se autoriza | Permiso que necesita | Cómo se revoca | Activación |
|---|---|---|---|---|---|
| 💼 LinkedIn | [11](../bots/11-linkedin/README.md) | OAuth, app en LinkedIn Developers | `w_member_social` | Aplicaciones autorizadas, en tu cuenta | Manual recomendada |
| ▶️ YouTube | [14](../bots/14-youtube/README.md) | OAuth, proyecto en Google Cloud | `youtube.force-ssl` | [Permisos de tu cuenta de Google](https://myaccount.google.com/permissions) | **Solo manual** |
| 🐘 Mastodon | [12](../bots/12-me-gusta/README.md) | Token creado en tu instancia | `write:favourites` | Preferencias → Desarrollo | Manual recomendada |
| 💬 WhatsApp | [15](../bots/15-whatsapp/README.md) | Token de Meta Business, plantilla aprobada | Enviar desde tu número | Meta Business | Evento |
| 💼 Slack | [10](../bots/10-notificador/README.md) | Incoming webhook | Escribir en **un** canal | Eliminar el webhook | Evento |
| 🎮 Discord | [10](../bots/10-notificador/README.md) | Webhook del canal | Escribir en **un** canal | Eliminar el webhook | Evento |
| 🧠 Claude | [05](../bots/05-ia-api/README.md) | Clave de la Consola de Anthropic | Llamar a la API, con costo | Borrar la clave en la Consola | Evento |

## Qué se puede y qué no

| Servicio | ✅ Razonable | ⛔ Prohibido | Fuente |
|---|---|---|---|
| LinkedIn | Publicar un texto tuyo, revisado por ti | Cuentas ajenas o falsas, spam, scraping, automatizar el sitio con clics | [Acuerdo de usuario](https://www.linkedin.com/legal/user-agreement) |
| YouTube | Me gusta a videos que elegiste, iniciado por ti | Me gusta automáticos, incentivos o intercambios de interacción | [Políticas para desarrolladores](https://developers.google.com/youtube/terms/developer-policies) |
| Mastodon | Favoritos a publicaciones que elegiste | Manipular métricas, ignorar las reglas de la instancia | Las reglas de tu instancia, en `/about` |
| WhatsApp | Plantillas aprobadas a quien aceptó recibirlas | Escribir sin consentimiento, difusión no solicitada, clientes no oficiales | [Política de mensajería](https://business.whatsapp.com/policy) |
| Slack | Alertas a un canal de tu equipo | Spam, publicar la URL del webhook | [Política de uso aceptable](https://slack.com/acceptable-use-policy) |
| Discord | Alertas a un servidor que administras | Spam, automatizar una cuenta de usuario | [Normas de la comunidad](https://discord.com/guidelines) |
| Claude | Clasificar o resumir con revisión humana | Usos fuera de la política, datos sin base legal | [Política de uso](https://www.anthropic.com/legal/aup) |

Las políticas cambian. Manda siempre el documento enlazado, no este resumen.

## Cómo conectar Slack o Discord

Los dos usan el [bot 10](../bots/10-notificador/README.md). Solo cambia una clave del JSON:

| | Slack | Discord |
|---|---|---|
| 1. Crear el webhook | App de Slack → *Incoming Webhooks* → elegir canal | Ajustes del canal → *Integraciones* → *Webhooks* |
| 2. Guardar la URL | `UBF_WEBHOOK_URL` en tu archivo de secretos | Igual |
| 3. En `bots.json` | `"field": "text"` | `"field": "content"` |
| 4. Probar | Déjalo en `"dry_run": true` y mira el archivo generado | Igual |
| 5. Encender | `"dry_run": false` | Igual |

## Reglas de seguridad para todos

- El secreto va en una variable de entorno `UBF_*`, en un archivo con permisos `600`. **Nunca** en `bots.json`, en Git, en un issue ni en un chat.
- Pide el permiso más chico que alcance.
- Un token por bot: si uno se filtra, revocas ese y el resto sigue.
- Empieza en `dry_run` y con una cuenta, canal o número de prueba.
- Ten ensayado el freno: `ubf disable ID_DEL_BOT`.

## Si se filtró un token

1. **Revócalo en la plataforma** (columna "Cómo se revoca"). Borrarlo de Git no sirve: ya se pudo haber copiado.
2. Detén el bot: `ubf disable ID_DEL_BOT`.
3. Revisa qué se hizo con él, en la plataforma y con `ubf status`.
4. Crea uno nuevo, actualiza el archivo de secretos y reinicia el servicio.

## Redes que no están

No hay bots para Instagram, Facebook, X ni TikTok. Cada una tiene su propio proceso de aprobación de apps, sus costos y sus reglas sobre automatización; se revisan antes de agregar un conector, no después.

Ver también: [Uso responsable](uso-responsable.md) · [Costos y canales](costos-y-canales.md) · [Seguridad](../SECURITY.md)
