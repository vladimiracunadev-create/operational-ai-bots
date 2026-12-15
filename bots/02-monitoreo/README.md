# 📡 Health check con alerta

[← Tipos de bot](../README.md)

![Cinco consultas seguidas generan solo dos eventos: uno al caer y otro al volver](../../docs/assets/bot-02-monitoreo.svg)

Consulta una URL y emite un evento **solo cuando cambia el estado**: `emit_down` al caer (o si la primera observación ya es una caída) y `emit_up` al recuperarse.

```json
{"type":"http_check","url":"http://127.0.0.1:9123/","expect_status":200,"request_timeout":5,"emit_down":"service.down","emit_up":"service.up"}
```

| Campo | Por defecto | Notas |
|---|---|---|
| `url` | obligatorio | `http` o `https`, sin credenciales |
| `expect_status` | `200` | Cualquier otro código cuenta como caído |
| `request_timeout` | `10` | Segundos, máximo 30 |
| `emit_down`, `emit_up` | sin evento | Tipo de evento a emitir |

## 🧪 Laboratorio

Desde la raíz del repositorio. En una terminal, levanta un servicio de prueba:

```sh
python -m http.server 9123 --bind 127.0.0.1
```

En otra, consúltalo:

```sh
python -m ubf --root lab-data --config bots/02-monitoreo/bots.json run monitor-web
python -m ubf --root lab-data --config bots/02-monitoreo/bots.json work
```

1. Con el servicio arriba no se genera nada en `lab-data/artifacts/`.
2. Deténlo con Ctrl+C y repite los dos comandos: aparece `*-alerta-caida.json`.
3. Repite otra vez: **no** hay una segunda alerta.
4. Levántalo y repite: aparece `*-aviso-recuperacion.json`.

## Límites

- No sigue redirecciones: un 301 o 302 se evalúa como tal.
- Mide código de estado, no el contenido de la respuesta.
- Un solo resultado cambia el estado; no hay umbral de fallos consecutivos.
- La alerta es un evento local. No envía correos ni mensajes todavía.
