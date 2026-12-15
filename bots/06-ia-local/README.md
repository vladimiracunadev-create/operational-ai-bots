# 🏠 Bot 06 · Resumen de documentos con IA local

[← Tipos de bot](../README.md)

![Resumen de documentos con IA local: cómo funciona](../../docs/assets/bot-06-ia-local.svg)

**Contenido:** [Qué resuelve](#-qué-resuelve) · [Qué lo activa](#-qué-lo-activa) · [Cómo funciona](#-cómo-funciona) · [Configuración](#️-configuración) · [Laboratorio](#-laboratorio) · [En producción](#-en-producción) · [Seguridad y prohibiciones](#-seguridad-y-prohibiciones) · [Límites](#-límites)

## 🎯 Qué resuelve

Quieres que una IA resuma actas, contratos o fichas, pero esos documentos **no pueden salir a internet**. Este bot habla con un modelo que corre en tu propio equipo: sin clave, sin costo por llamada y sin enviar nada afuera.

**Úsalo para**

- Documentos privados o bajo confidencialidad
- Procesar mucho volumen sin pagar por llamada
- Trabajar sin conexión

**No lo uses para**

- Equipos con poca memoria: un modelo pequeño pide varios GB de RAM
- Cuando necesitas la calidad de un modelo grande: compara con el [bot 05](../05-ia-api/README.md)

## ⚡ Qué lo activa

Un bot no hace nada hasta que algo lo dispara. Los disparadores se declaran en `triggers` y se pueden combinar.

| Activación | Cuándo | Ejemplo |
|---|---|---|
| **A mano** | Cuando dejas un documento para resumir | `ubf run resumen-acta` |
| **Cron** | Resumir de noche, con la máquina libre | `{"type":"cron","expr":"0 1 * * *"}` |
| **Evento** | Cuando otro bot detecta un documento nuevo | `docs.cambiaron`, emitido por el [vigilante de archivos (07)](../07-archivos/README.md) |

## 🔍 Cómo funciona

1. Lee el archivo desde `data/` (hasta 100 kB).
2. Lo envía a `http://127.0.0.1:11434/v1/chat/completions`, la API compatible con OpenAI que exponen Ollama, llama.cpp y LM Studio.
3. Un modelo en CPU puede tardar minutos: la llamada corre en un hilo y el worker sigue renovando su lease, así que nadie le roba la ejecución.
4. Quita el bloque `<think>` que anteponen algunos modelos de razonamiento y guarda la respuesta como Markdown.

## ⚙️ Configuración

```json
{"type":"llm","name":"resumen","provider":"local","task":"summarize",
 "model":"llama3.2","source":"acta.txt","request_timeout":300,
 "instructions":"Entrega acuerdos, responsables y fechas, en viñetas."}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `provider` | obligatorio | `local` |
| `model` | obligatorio | El nombre que tiene en tu servidor, por ejemplo lo que muestra `ollama list` |
| `base_url` | `http://127.0.0.1:11434/v1` | Solo direcciones de loopback |
| `task` | obligatorio | `summarize`, o `classify` con `labels` como en el bot 05 |
| `source` o `fields` | uno de los dos | Archivo de `data/`, o campos del evento |
| `request_timeout` | `120` | Segundos, máximo 600 |

## 🧪 Laboratorio

Los comandos se ejecutan desde la raíz del repositorio.

**Sin instalar nada**, con un servidor de mentira que responde un texto fijo. En una terminal:

```sh
python bots/06-ia-local/ia_simulada.py
```

En otra:

```sh
python -m ubf --root lab-data --config bots/06-ia-local/bots.json init
cp bots/06-ia-local/acta.txt lab-data/data/
python -m ubf --root lab-data --config bots/06-ia-local/bots.json run resumen-simulado
python -m ubf --root lab-data --config bots/06-ia-local/bots.json work
```

En `lab-data/artifacts/` queda un `.md`.

**Con un modelo de verdad**: instala [Ollama](https://ollama.com), ejecuta `ollama pull llama3.2` y lanza `resumen-acta` en lugar de `resumen-simulado`.

> Este bot se probó contra el servidor simulado y en tests. No se ha ejecutado con un modelo real desde este repositorio.

## 🏭 En producción

![Arquitectura de producción del bot 06: activación, motor, acción y resultado](../../docs/assets/prod-06.svg)

| Pieza | Con qué |
|---|---|
| Dónde corre | Un servidor, VM o equipo que esté siempre encendido |
| Qué lo mantiene vivo | systemd ejecutando `python -m ubf --root /var/lib/bots --config bots/06-ia-local/bots.json daemon` (o `serve` si recibe webhooks) |
| Dónde queda el estado | `runtime.db` dentro de `--root`. Inclúyelo en tus respaldos |
| Cómo se detiene | `ubf disable resumen-simulado` pausa el bot; `systemctl stop` detiene el motor |
| Cómo se sabe qué hizo | `ubf status`, `ubf trace ID` y `ubf dlq list` |

**Lo específico de este bot**

- Ollama corre como su propio servicio en la misma máquina. Declara `After=ollama.service` en la unidad de systemd del bot.
- Dimensiona `request_timeout` y `timeout_seconds` con una medición real en tu hardware.
- El worker es secuencial: si un resumen tarda 5 minutos, dale a este bot su propio `--root` para que no atrase a los demás.
- Un resumen puede omitir o inventar. El documento original sigue siendo la fuente.

La instalación paso a paso (servicio, secretos, webhook, checklist) está en la [guía de producción](../../docs/produccion.md).

## 🔒 Seguridad y prohibiciones

**Seguridad y autorización**

- El modelo debe escuchar solo en `127.0.0.1`. Ollama no trae autenticación: no lo expongas a la red.

**Prohibido**

- ⛔ Publicar un resumen como si lo hubiera verificado una persona.

## 🚧 Límites

- Solo texto UTF-8, hasta 100 kB. No lee PDF ni Word.
- La calidad y la velocidad dependen del modelo y de tu equipo.
