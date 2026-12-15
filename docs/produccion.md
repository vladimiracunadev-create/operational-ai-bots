# 🏭 Cómo poner un bot en producción

[← Índice](README.md)

Un bot es interesante por lo que lo activa: deja de ser un script que alguien tiene que acordarse de correr. Por lo mismo tiene poder, porque va a actuar cuando nadie esté mirando. Esta guía cubre las dos cosas: **cómo se activa** y **cómo se opera con seguridad**.

![Arquitectura de producción: cinco medios de activación, un servidor con proxy, worker y SQLite, y las salidas hacia archivos, chat y APIs](assets/produccion.svg)

> [!IMPORTANT]
> El proyecto está en fase de laboratorio y no ha pasado una auditoría de seguridad. Esta es la forma recomendada de desplegarlo para cargas internas y acotadas. Lee los [límites](#-qué-falta-para-algo-crítico) antes de ponerle algo crítico encima.

## ⚡ Qué puede activar a un bot

| Medio | Quién dispara | Cómo se configura | Qué tiene que estar corriendo | Bueno para |
|---|---|---|---|---|
| **A mano** | Una persona | `{"type":"manual"}` y `ubf run ID` | Un `work`, o el servicio | Lo que requiere que alguien decida |
| **Intervalo** | El reloj | `{"type":"interval","seconds":300}` | `daemon` o `serve` | Vigilar algo cada N minutos |
| **Cron** | El calendario | `{"type":"cron","expr":"0 8 * * 1","timezone":"America/Santiago"}` | `daemon` o `serve` | Informes, respaldos, cierres |
| **Evento** | Otro bot | `{"type":"event","event":"service.down"}` | `daemon` o `serve` | Cadenas: detectar y después avisar |
| **Archivo** | Otro proceso de la máquina | Deja un `.json` en `<root>/inbox/`; llega como `file.received` | `daemon` o `serve` | Integrar sistemas que solo saben escribir archivos |
| **Webhook** | Otro sistema, por HTTP | `POST /api/events` con `Authorization: Bearer …` | `serve` con `UBF_WEBHOOK_TOKEN` | Formularios, CI, aplicaciones |

## 🛠️ Instalación en un servidor Linux con systemd

**1. Usuario y carpetas.** El bot no necesita ser root.

```bash
sudo useradd --system --home-dir /var/lib/bots --create-home bots
```

```bash
sudo git clone https://github.com/vladimiracunadev-create/operational-ai-bots.git /opt/operational-ai-bots
```

**2. La configuración**, fuera del clon para que un `git pull` no la pise. Parte copiando la de un bot:

```bash
sudo install -D -m 644 /opt/operational-ai-bots/bots/10-notificador/bots.json /etc/bots/bots.json
```

**3. Los secretos**, en un archivo que solo lee root. En `bots.json` va el *nombre* de la variable, nunca el valor.

```bash
sudo install -m 600 /dev/null /etc/bots/secretos.env
```

```ini
# /etc/bots/secretos.env
UBF_WEBHOOK_TOKEN=un-token-largo-y-aleatorio
UBF_WEBHOOK_URL=https://hooks.example.com/...
UBF_ANTHROPIC_API_KEY=...
```

**4. El servicio**, en `/etc/systemd/system/bots.service`:

```ini
[Unit]
Description=Operational AI Bots
After=network-online.target
Wants=network-online.target

[Service]
User=bots
WorkingDirectory=/opt/operational-ai-bots
EnvironmentFile=/etc/bots/secretos.env
ExecStart=/usr/bin/python3 -m ubf --root /var/lib/bots --config /etc/bots/bots.json serve
Restart=always
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/var/lib/bots

[Install]
WantedBy=multi-user.target
```

Usa `daemon` en lugar de `serve` si ningún bot recibe webhooks: así no se abre ningún puerto.

**5. Arrancar y comprobar.**

```bash
sudo systemctl daemon-reload
```

```bash
sudo systemctl enable --now bots
```

```bash
journalctl -u bots -f
```

## 🌍 Recibir webhooks desde afuera

`serve` escucha solo en `127.0.0.1:8765` y su panel no pide clave. Para que otro sistema lo llame, pon delante un proxy con TLS que deje pasar **únicamente** `/api/events`. Con Caddy:

```text
bots.tudominio.cl {
    handle /api/events {
        reverse_proxy 127.0.0.1:8765
    }
    respond 404
}
```

El otro sistema llama así:

```bash
curl -X POST https://bots.tudominio.cl/api/events -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"type":"pedido.atrasado","id":"pedido-A-77","payload":{"pedido":"A-77","cliente":"Panadería Norte","dias":5}}'
```

- Sin token, o con uno malo: `401` y no pasa nada.
- Con token bueno: `202` y el evento queda en la cola.
- El mismo `id` otra vez: `202`, pero **no se ejecuta dos veces**. Haz que quien llama mande un `id` estable y sus reintentos serán inofensivos.

## 🖥️ Si no tienes systemd

| Entorno | Cómo |
|---|---|
| Linux con cron | `* * * * * cd /opt/operational-ai-bots && python3 -m ubf --root /var/lib/bots --config /etc/bots/bots.json tick` |
| Windows | Programador de tareas, cada 1 minuto, con `python -m ubf ... tick` |
| macOS | Un agente de `launchd` que ejecute `daemon` |

Solo Linux está probado. Windows y macOS son metas de diseño; ver [VALIDACION](../VALIDACION.md).

## 🎛️ Día a día

| Pregunta | Comando |
|---|---|
| ¿Está corriendo? | `systemctl status bots` |
| ¿Qué hizo hoy? | `ubf status` |
| ¿Por qué hizo eso? | `ubf trace ID_DE_CORRELACION` |
| ¿Qué falló? | `ubf dlq list` |
| Ya lo arreglé, que lo intente de nuevo | `ubf dlq retry ID_EJECUCION` |
| **Páralo ahora** | `ubf disable ID_DEL_BOT` |

`ubf` abrevia `python3 -m ubf --root /var/lib/bots --config /etc/bots/bots.json`, ejecutado como el usuario `bots`.

## ✅ Checklist antes de encenderlo

- [ ] Lo probé con su laboratorio, y con `dry_run: true` si actúa hacia afuera.
- [ ] Tiene `timeout_seconds` y una política de `retry`.
- [ ] Ningún secreto está en `bots.json` ni en Git.
- [ ] Los tokens tienen el permiso mínimo que necesita el bot.
- [ ] Sé qué pasa si se ejecuta dos veces.
- [ ] Sé cómo pararlo, y lo ensayé.
- [ ] Alguien revisa la DLQ.
- [ ] `runtime.db` y la config están en un respaldo.
- [ ] Si actúa en nombre de una persona o una marca, leí la [guía de uso responsable](uso-responsable.md).

## 🚧 Qué falta para algo crítico

- Un solo servidor: no hay alta disponibilidad.
- El worker es secuencial: un bot lento atrasa a los demás. Sepáralos en servicios con distinto `--root`.
- El panel no tiene autenticación ni roles. No lo expongas.
- Los payloads se guardan sin cifrar y no hay retención automática.
- No envía alertas sobre sí mismo: que el servicio esté vivo lo vigilas desde afuera.
- Los efectos externos son *al menos una vez*, salvo donde un bot documente otra cosa.
