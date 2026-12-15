# 💰 Costos de API y canales de comunicación

[← Índice](README.md)

El motor es gratis y corre en tu equipo. Lo que puede costar es **el servicio con el que habla un bot**. Cifras revisadas en las páginas oficiales el **15 de diciembre de 2026**; cambian, así que confirma en el enlace antes de presupuestar.

## Cuánto cuesta cada bot

| Bot | Servicio | Costo de la API | Límite a tener presente | Fuente |
|---|---|---|---|---|
| 01, 02, 03, 04, 07, 09 | Ninguno | $0 | Tu disco y tu CPU | |
| 06 IA local | Ollama en tu equipo | $0 por llamada | RAM, electricidad y tiempo | |
| 05 IA por API | Claude | Por token, ver abajo | Límites de tu cuenta | [Precios](https://platform.claude.com/docs/en/about-claude/pricing) |
| 08 Valor en una API | La API que consultes | Depende de ella | Su cuota | |
| 10 Notificador | Slack o Discord por webhook | Sin cobro por mensaje | Límites de frecuencia de la plataforma | |
| 11 LinkedIn | Share on LinkedIn | Producto de autoservicio | 150 llamadas por miembro al día, según su página | [Documentación](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/share-on-linkedin) |
| 12 Me gusta | Mastodon | $0 | 300 llamadas cada 5 minutos por cuenta | [Límites](https://docs.joinmastodon.org/api/rate-limits/) |
| 13 Visitas web | Tu sitio | $0 | Tu propio hosting | |
| 14 YouTube | YouTube Data API v3 | Se mide en cuota | 10.000 unidades al día; cada me gusta gasta 50, unos **200 al día** | [Cuotas](https://developers.google.com/youtube/v3/determine_quota_cost) |
| 15 WhatsApp | WhatsApp Business Platform | **Por mensaje entregado**, según categoría y país | Plantillas aprobadas | [Precios y tarifario](https://developers.facebook.com/docs/whatsapp/pricing) |

Para WhatsApp no ponemos una cifra: depende del país y de la categoría de la plantilla. Chile tiene tarifario propio; descárgalo desde el enlace.

## La IA por API, con números

Precios de Claude en USD por millón de tokens:

| Modelo | Entrada | Salida | 1.000 tickets, aprox. | 10.000 tickets, aprox. |
|---|---:|---:|---:|---:|
| `claude-haiku-5-5` | 0,10 | 0,50 | **US$ 0,20** | US$ 2 |
| `claude-sonnet-5-5` | 2 | 10 | **US$ 4** | US$ 40 |
| `claude-opus-5-5` (por defecto) | 4 | 20 | **US$ 8** | US$ 80 |

Supuesto del cálculo: 500 tokens de entrada y 300 de salida por ticket, incluido lo que el modelo razone. Es un orden de magnitud, no una cotización: mídelo con tus propios tickets. El modelo se cambia con el campo `model` del [bot 05](../bots/05-ia-api/README.md).

Para no llevarte sorpresas: pon un límite de gasto en la Consola, manda solo los campos necesarios en `fields` y recuerda que **cada reintento es otra llamada**.

## Qué canal usar para avisar

Un aviso sirve si alguien lo lee a tiempo. Elige por urgencia:

| Situación | Canal recomendado | Por qué | Bot |
|---|---|---|---|
| Algo crítico se cayó, hay que actuar ya | **WhatsApp** a la persona de turno | Llega al teléfono | [15](../bots/15-whatsapp/README.md) |
| Algo falló, se ve hoy | **Slack** o **Discord** | Lo ve el equipo y queda el hilo | [10](../bots/10-notificador/README.md) |
| Información de rutina | **Un informe** | No interrumpe a nadie | [09](../bots/09-informes/README.md) |
| Constancia de que algo pasó | **Archivo y auditoría** | No necesita lector inmediato | [01](../bots/01-jobs/README.md) |
| Algo para el público | **LinkedIn**, con aprobación previa | Es difusión, no alerta | [11](../bots/11-linkedin/README.md) |

## Comparación de canales

| Canal | Qué tan rápido se ve | Costo por aviso | Esfuerzo para conectarlo | ¿Disponible aquí? |
|---|---|---|---|---|
| WhatsApp | Minutos | Por mensaje | Alto: cuenta Business y plantilla aprobada | ✅ Bot 15 |
| Slack | Minutos, en horario de trabajo | Sin cobro por mensaje | Bajo: crear un webhook | ✅ Bot 10 |
| Discord | Minutos | Sin cobro por mensaje | Bajo: crear un webhook | ✅ Bot 10 |
| Sistema propio | Lo que tarde tu sistema | El tuyo | Bajo: recibir un `POST` JSON | ✅ Bot 10 |
| Correo | Horas | Según proveedor | Medio | ❌ Todavía no |
| SMS | Minutos | Por mensaje | Medio: proveedor externo | ❌ Todavía no |

## Una combinación que funciona

1. El [monitoreo](../bots/02-monitoreo/README.md) detecta la caída. Costo: cero.
2. Todas las caídas van a **Slack**. Costo: cero.
3. Solo la caída del sitio de ventas va además por **WhatsApp**. Costo: pocos mensajes al mes.
4. Los lunes, un [informe](../bots/09-informes/README.md) resume la semana. Costo: cero.

Se paga solo por lo que de verdad tiene que interrumpir a alguien.
