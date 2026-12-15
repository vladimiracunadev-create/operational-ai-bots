# 🛡️ Uso responsable de bots

[← Índice](README.md)

La misma pieza de código que publica tu artículo puede llenar una red de spam, y la que revisa tu sitio puede inflar visitas falsas. **La diferencia está en de quién es la cuenta, a quién afecta y si hay una persona que responde por lo que el bot hace.**

Este repositorio es un laboratorio para aprender y para automatizar lo propio. Quien configura y enciende un bot es responsable de lo que haga.

El detalle de cada plataforma (cómo se autoriza, qué está prohibido y cómo se revoca un token) está en [Redes y canales](redes.md).

## Cinco preguntas antes de encender uno

1. **¿La cuenta, el sitio o los datos son míos**, o tengo permiso por escrito?
2. **¿La plataforma lo permite?** Lee sus términos. Que algo se pueda programar no significa que esté autorizado.
3. **¿Me sentiría cómodo si se supiera que esto lo hizo un bot?** Si la gracia depende de que parezca una persona, es engaño.
4. **¿Qué pasa si corre mil veces por un error mío?** Si la respuesta asusta, falta un tope.
5. **¿Puedo pararlo en un minuto?** Aquí: `ubf disable ID_DEL_BOT`.

## Dónde está la línea

| Bot | ✅ Uso legítimo | ⛔ Mal uso |
|---|---|---|
| [LinkedIn](../bots/11-linkedin/README.md) | Publicar un texto tuyo en tu perfil | Spam, publicaciones en serie, cuentas ajenas o falsas |
| [Me gusta en Mastodon](../bots/12-me-gusta/README.md) | Marcar publicaciones que leíste y elegiste | Inflar métricas, granjas de likes, campañas coordinadas |
| [Me gusta en YouTube](../bots/14-youtube/README.md) | Videos que viste, lanzado por ti | Automatizarlo por horario, intercambios de likes |
| [WhatsApp](../bots/15-whatsapp/README.md) | Avisos a quien aceptó recibirlos | Difusión, escribir sin consentimiento, clientes no oficiales |
| [Visitas web](../bots/13-visitas-web/README.md) | Revisar que tus páginas abran | Tráfico falso, fraude publicitario, saturar un sitio |
| [Notificador](../bots/10-notificador/README.md) | Avisos a tu equipo | Mensajes masivos no solicitados |
| [Valor en una API](../bots/08-valor-api/README.md) | Consultar con una frecuencia razonable | Martillar una API o saltarse su cuota |
| [IA por API](../bots/05-ia-api/README.md) | Ordenar tickets para que los atienda una persona | Decidir sobre personas sin revisión, o enviar datos sin derecho a hacerlo |

## Qué frenos trae el código

| Freno | Dónde |
|---|---|
| Simulación por defecto (`dry_run: true`) | LinkedIn, Mastodon, YouTube, WhatsApp, notificador |
| Tope por 24 horas, con un máximo que la config no puede superar | LinkedIn (5), Mastodon (30), YouTube (30), WhatsApp (100) |
| Registro de lo ya hecho, para no repetir | LinkedIn, Mastodon, YouTube, WhatsApp |
| Activación solo manual, exigida por el motor | YouTube |
| Qué se publica o se marca sale de la config, no de un evento externo | LinkedIn, Mastodon, YouTube |
| Solo APIs oficiales; no se simulan clics en un navegador | LinkedIn, Mastodon, YouTube, WhatsApp |
| `robots.txt`, pausa mínima, máximo 20 páginas e identificación como bot | Visitas web |
| IA local restringida a `127.0.0.1` | IA local |
| Secretos solo por variables de entorno `UBF_*` | Todos los que usan claves o tokens |
| Auditoría de cada paso | Todos |

Estos frenos reducen los accidentes. **No impiden que alguien decida usar mal el código**, ni reemplazan leer los términos de la plataforma o la ley que te aplique (en Chile, por ejemplo, la Ley 19.628 sobre protección de datos personales y la Ley 21.459 sobre delitos informáticos).

## Qué no vas a encontrar aquí

A propósito, este repositorio no incluye ni va a incluir:

- Evasión de CAPTCHA o de sistemas antibot.
- Rotación de IPs, de cuentas o de identidades.
- Likes, seguidores o comentarios por palabra clave o a escala.
- Extracción masiva de perfiles o de datos personales.
- Generación de tráfico o de clics en publicidad.
