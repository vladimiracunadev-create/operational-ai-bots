# 🧩 Bot, agente, skill y plugin: en qué se diferencian

[← Índice](README.md)

Este repositorio **complementa** a los agentes, las skills y los plugins. No compite con ellos: aporta la parte que se ejecuta sola, a su hora o ante un evento, y deja registro. Y un bot puede poner un motor de IA en medio cuando un paso necesita criterio.

![El bot ejecuta, el agente decide, la skill sabe cómo y el plugin empaqueta](assets/conceptos.svg)

## En una frase

- 🤖 **Bot:** *hace* algo cuando se cumple una condición.
- 🧠 **Agente:** *decide* qué hacer para lograr un objetivo.
- 📘 **Skill:** *sabe cómo* se hace una tarea.
- 🔌 **Plugin:** *empaqueta* capacidades para instalarlas en una herramienta.

## Comparación

| | 🤖 Bot | 🧠 Agente | 📘 Skill | 🔌 Plugin |
|---|---|---|---|---|
| Qué es | Una automatización | Un modelo de IA con herramientas y un objetivo | Instrucciones reutilizables, a veces con scripts | Un paquete instalable |
| Quién lo inicia | Un horario, un evento o una persona | Una persona, otro agente o un bot | El agente, cuando la tarea calza | Lo instala una persona; después se usan sus partes |
| Quién decide los pasos | Quien lo configuró | El modelo, sobre la marcha | La skill los propone, el agente los aplica | No decide: aporta piezas |
| ¿Necesita IA? | No. Puede usarla en un paso | Sí | Se usa a través de un agente | Depende de lo que traiga |
| ¿Es predecible? | Sí, salvo el paso que use IA | Menos | Orienta, no garantiza | Depende de lo que traiga |
| Ejemplo | «Cada 5 minutos revisa si mi web responde» | «Averigua por qué se cayó mi web» | «Así se diagnostica una caída en mis servidores» | «Kit de operaciones: skills + agentes + conexión a mi monitoreo» |

## Un mismo caso, con los cuatro

Se cae una web a las 3 de la mañana:

1. El **bot** de monitoreo lo detecta y emite `service.down`.
2. Otro bot reacciona a ese evento y le pasa el problema a un **agente**.
3. El agente usa una **skill** de diagnóstico para revisar logs en el orden correcto.
4. La skill y el acceso a los logs llegaron instalados en un **plugin**.
5. El agente propone la causa, y el bot la deja registrada para que una persona decida.

## Dónde entra la IA en un bot

```mermaid
flowchart LR
  A[⏱️ Disparador] --> B[🤖 Bot<br/>reglas]
  B --> C{¿Este paso<br/>necesita criterio?}
  C -->|No| E[⚙️ Acción]
  C -->|Sí| D[🧠 Motor IA o agente<br/>+ skills]
  D --> V[✅ Validación<br/>y límites]
  V --> E
  E --> F[📋 Auditoría]
```

La regla de diseño: **el bot mantiene el control.** Decide cuándo se llama a la IA, con qué datos, cuánto puede tardar y qué se hace con la respuesta. Lo que devuelve un modelo se trata como dato a validar, nunca como una orden a ejecutar.

## Qué existe hoy aquí

| Pieza | Estado |
|---|---|
| Bots programados, por eventos y manuales | ✅ Disponible |
| Monitoreo, ETL y backup | ✅ Disponible, ver [tipos de bot](../bots/README.md) |
| Reintentos, timeouts, DLQ y auditoría | ✅ Disponible |
| Acción que llama a un modelo por API (Claude) | ✅ Disponible, ver [bot 05](../bots/05-ia-api/README.md) |
| Acción que llama a un modelo local (Ollama y compatibles) | ✅ Disponible, ver [bot 06](../bots/06-ia-local/README.md) |
| Acción que delega en un agente con skills | 🔭 Diseño, **no implementada** |

## Repositorios que se complementan con este

- [operational-ai-agents](https://github.com/vladimiracunadev-create/operational-ai-agents): agentes operativos.
- [claude-skills-toolkit](https://github.com/vladimiracunadev-create/claude-skills-toolkit): skills para Claude Code.
- [mcp-ollama-local](https://github.com/vladimiracunadev-create/mcp-ollama-local): modelos locales con herramientas, un candidato natural a motor de IA para estos bots.
